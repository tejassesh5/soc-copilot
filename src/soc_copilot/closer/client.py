from __future__ import annotations

import httpx


class CloserUnavailable(Exception):
    pass


class CloserClient:
    def __init__(self, base_url: str = "http://localhost:8000") -> None:
        self._base = base_url.rstrip("/")

    async def promote(self, title: str, body: str) -> str:
        payload = {"title": title, "text": body}
        try:
            async with httpx.AsyncClient() as client:
                r = await client.post(
                    f"{self._base}/api/cti/ingest/text",
                    json=payload,
                    timeout=10,
                )
                r.raise_for_status()
                return r.json()["id"]
        except httpx.ConnectError as e:
            raise CloserUnavailable(str(e)) from e
