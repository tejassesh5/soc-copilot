from __future__ import annotations

import json
import structlog

from soc_copilot.ingestor.models import Alert
from soc_copilot.triager.gateway import LLMGateway, GatewayError, strip_fences
from soc_copilot.triager.models import TriageResult

log = structlog.get_logger()

TRIAGE_PROMPT = """\
You are a SOC analyst triaging a security alert.

Alert:
{alert_raw}

Similar past alerts (for context — empty means no prior history):
{similar}

Relevant detection rules (empty means none loaded):
{rules}

Determine if this alert is a true positive, false positive, or needs further review.

Respond ONLY with valid JSON (no markdown fences):
{{
  "verdict": "tp" or "fp" or "needs_review",
  "reasoning": "concise explanation of your decision",
  "techniques": ["T1110"],
  "matched_rule_ids": ["rule-id-1"],
  "suggested_action": "hunt" or "escalate" or "close" or "monitor"
}}"""


class TriageEngine:
    def __init__(self, store, rule_client, gateway: LLMGateway) -> None:
        self._store = store
        self._rule_client = rule_client
        self._gateway = gateway

    async def triage(self, alert: Alert) -> TriageResult:
        similar: list[dict] = []
        if self._store:
            try:
                similar = await self._store.search(alert.raw, limit=3)
            except Exception as e:
                log.warning("engine.store_search_failed", error=str(e))

        rules: list[dict] = []
        try:
            rules = await self._rule_client.fetch_rules()
        except Exception as e:
            log.warning("engine.rule_fetch_failed", error=str(e))

        similar_text = "\n".join(
            f"- [{s.get('severity', '?')}] {s.get('title', s.get('raw', ''))[:150]}"
            for s in similar
        ) or "none"

        rules_text = "\n".join(
            f"- [{r.get('id', '?')}] {r.get('title', '?')} ({', '.join(r.get('attack_techniques', []))})"
            for r in rules[:20]
        ) or "none"

        prompt = TRIAGE_PROMPT.format(
            alert_raw=alert.raw[:3000],
            similar=similar_text,
            rules=rules_text,
        )

        try:
            raw = self._gateway.complete(prompt)
            raw = strip_fences(raw)
            data = json.loads(raw)
        except (GatewayError, json.JSONDecodeError, Exception) as e:
            return TriageResult(
                verdict="needs_review",
                reasoning="",
                error=str(e),
            )

        return TriageResult(
            verdict=data.get("verdict", "needs_review"),
            reasoning=data.get("reasoning", ""),
            techniques=data.get("techniques", []),
            matched_rule_ids=data.get("matched_rule_ids", []),
            suggested_action=data.get("suggested_action", "monitor"),
        )
