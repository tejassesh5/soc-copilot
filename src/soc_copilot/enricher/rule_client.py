from __future__ import annotations

import httpx
import structlog

log = structlog.get_logger()


class RuleClient:
    def __init__(self, base_url: str = "http://localhost:8000") -> None:
        self._base = base_url.rstrip("/")

    async def fetch_rules(self) -> list[dict]:
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                r = await client.get(f"{self._base}/api/rules/")
                r.raise_for_status()
                return r.json()
        except Exception as e:
            log.warning("rule_client.fetch_failed", error=str(e))
            return []
