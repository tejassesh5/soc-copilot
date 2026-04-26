from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from soc_copilot.api.deps import get_db
from soc_copilot.db import AlertRecord, TriageRecord
from soc_copilot.ingestor.normalizer import normalize

router = APIRouter()


@router.get("")
async def list_alerts(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AlertRecord).order_by(AlertRecord.created_at.desc()))
    alerts = result.scalars().all()
    return [
        {
            "id": a.id, "title": a.title, "source": a.source,
            "severity": a.severity, "triaged": a.triaged,
            "created_at": a.created_at.isoformat(),
        }
        for a in alerts
    ]


@router.post("")
async def ingest_alert(body: dict, request: Request, db: AsyncSession = Depends(get_db)):
    source = body.pop("_source", "webhook") if "_source" in body else "webhook"
    alert = normalize(body, source=source)

    record = AlertRecord(
        id=alert.id,
        title=alert.title,
        source=alert.source,
        severity=alert.severity,
        raw=alert.raw,
        fields=alert.fields,
    )
    db.add(record)
    await db.commit()

    vs = getattr(request.app.state, "vector_store", None)
    if vs:
        try:
            await vs.upsert(alert.id, alert.raw, {
                "title": alert.title,
                "severity": alert.severity,
                "source": alert.source,
                "raw": alert.raw[:500],
            })
        except Exception:
            pass

    return {
        "id": record.id, "title": record.title, "source": record.source,
        "severity": record.severity, "triaged": record.triaged,
        "created_at": record.created_at.isoformat(),
    }


@router.get("/{alert_id}")
async def get_alert(alert_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AlertRecord).where(AlertRecord.id == alert_id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    triage_result = await db.execute(
        select(TriageRecord).where(TriageRecord.alert_id == alert_id)
    )
    triage = triage_result.scalar_one_or_none()
    return {
        "id": alert.id, "title": alert.title, "source": alert.source,
        "severity": alert.severity, "raw": alert.raw, "fields": alert.fields,
        "triaged": alert.triaged, "created_at": alert.created_at.isoformat(),
        "triage": {
            "id": triage.id,
            "verdict": triage.verdict,
            "reasoning": triage.reasoning,
            "techniques": triage.techniques,
            "matched_rule_ids": triage.matched_rule_ids,
            "suggested_action": triage.suggested_action,
            "confirmed": triage.confirmed,
            "confirmed_cti_id": triage.confirmed_cti_id,
        } if triage else None,
    }


@router.delete("/{alert_id}")
async def delete_alert(alert_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AlertRecord).where(AlertRecord.id == alert_id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    vs = getattr(request.app.state, "vector_store", None)
    if vs:
        try:
            await vs.delete(alert_id)
        except Exception:
            pass
    await db.delete(alert)
    await db.commit()
    return {"deleted": alert_id}
