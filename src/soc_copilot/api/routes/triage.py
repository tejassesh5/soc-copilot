from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from soc_copilot.api.deps import get_db
from soc_copilot.closer.client import CloserClient, CloserUnavailable
from soc_copilot.config import get_settings
from soc_copilot.db import AlertRecord, TriageRecord
from soc_copilot.enricher.rule_client import RuleClient
from soc_copilot.triager.engine import TriageEngine
from soc_copilot.triager.gateway import LLMGateway

router = APIRouter()


class ConfirmRequest(BaseModel):
    verdict: str  # tp or fp


@router.post("/{alert_id}/triage")
async def run_triage(alert_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AlertRecord).where(AlertRecord.id == alert_id))
    alert_record = result.scalar_one_or_none()
    if not alert_record:
        raise HTTPException(status_code=404, detail="Alert not found")

    vs = getattr(request.app.state, "vector_store", None)
    settings = get_settings()
    gateway = LLMGateway(gemini_api_key=settings.gemini_api_key, groq_api_key=settings.groq_api_key)
    rule_client = RuleClient(base_url=settings.detection_forge_url)
    engine = TriageEngine(store=vs, rule_client=rule_client, gateway=gateway)

    from soc_copilot.ingestor.models import Alert
    alert = Alert(
        id=alert_record.id,
        title=alert_record.title,
        source=alert_record.source,
        severity=alert_record.severity,
        raw=alert_record.raw,
        fields=alert_record.fields or {},
    )
    triage_result = await engine.triage(alert)

    existing = await db.execute(select(TriageRecord).where(TriageRecord.alert_id == alert_id))
    triage_row = existing.scalar_one_or_none()
    if triage_row:
        triage_row.verdict = triage_result.verdict
        triage_row.reasoning = triage_result.reasoning
        triage_row.techniques = triage_result.techniques
        triage_row.matched_rule_ids = triage_result.matched_rule_ids
        triage_row.suggested_action = triage_result.suggested_action
        triage_row.confirmed = False
        triage_row.confirmed_cti_id = None
    else:
        triage_row = TriageRecord(
            id=str(uuid.uuid4()),
            alert_id=alert_id,
            verdict=triage_result.verdict,
            reasoning=triage_result.reasoning,
            techniques=triage_result.techniques,
            matched_rule_ids=triage_result.matched_rule_ids,
            suggested_action=triage_result.suggested_action,
        )
        db.add(triage_row)

    alert_record.triaged = True
    await db.commit()

    return {
        "id": triage_row.id,
        "alert_id": alert_id,
        "verdict": triage_result.verdict,
        "reasoning": triage_result.reasoning,
        "techniques": triage_result.techniques,
        "matched_rule_ids": triage_result.matched_rule_ids,
        "suggested_action": triage_result.suggested_action,
        "error": triage_result.error,
    }


@router.post("/{alert_id}/confirm")
async def confirm_verdict(
    alert_id: str, body: ConfirmRequest, request: Request, db: AsyncSession = Depends(get_db)
):
    triage_result = await db.execute(select(TriageRecord).where(TriageRecord.alert_id == alert_id))
    triage_row = triage_result.scalar_one_or_none()
    if not triage_row:
        raise HTTPException(status_code=404, detail="No triage record — run triage first")
    if triage_row.confirmed:
        raise HTTPException(status_code=409, detail="Already confirmed")

    alert_result = await db.execute(select(AlertRecord).where(AlertRecord.id == alert_id))
    alert_record = alert_result.scalar_one_or_none()

    cti_id: str | None = None
    if body.verdict == "tp":
        settings = get_settings()
        forge = CloserClient(base_url=settings.detection_forge_url)
        title = f"[SOC-Copilot TP] {alert_record.title if alert_record else alert_id}"
        body_text = (
            f"{triage_row.reasoning}\n\n"
            f"Severity: {alert_record.severity if alert_record else '?'}\n"
            f"Techniques: {', '.join(triage_row.techniques)}\n"
            f"Suggested action: {triage_row.suggested_action}"
        )
        try:
            cti_id = await forge.promote(title, body_text)
        except CloserUnavailable:
            raise HTTPException(status_code=503, detail="detection-forge unavailable")

    triage_row.confirmed = True
    triage_row.confirmed_cti_id = cti_id
    await db.commit()

    return {
        "alert_id": alert_id,
        "confirmed": True,
        "verdict": body.verdict,
        "confirmed_cti_id": cti_id,
    }
