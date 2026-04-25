from __future__ import annotations

import structlog
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Distance, PointIdsList, PointStruct, VectorParams

log = structlog.get_logger()

COLLECTION = "soc_alerts"
VECTOR_SIZE = 384


class AlertStore:
    def __init__(self, host: str = "localhost", port: int = 6333) -> None:
        self._client = AsyncQdrantClient(host=host, port=port, timeout=3)
        self._encoder = None

    def _get_encoder(self):
        if self._encoder is None:
            from sentence_transformers import SentenceTransformer
            self._encoder = SentenceTransformer("all-MiniLM-L6-v2")
        return self._encoder

    def _embed(self, text: str) -> list[float]:
        result = self._get_encoder().encode(text, normalize_embeddings=True)
        return result.tolist() if hasattr(result, "tolist") else list(result)

    async def ensure_collection(self) -> None:
        cols = await self._client.get_collections()
        names = [c.name for c in cols.collections]
        if COLLECTION not in names:
            await self._client.create_collection(
                collection_name=COLLECTION,
                vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
            )

    async def upsert(self, alert_id: str, text: str, payload: dict) -> None:
        vector = self._embed(text)
        await self._client.upsert(
            collection_name=COLLECTION,
            points=[PointStruct(id=alert_id, vector=vector, payload=payload)],
        )

    async def search(self, query: str, limit: int = 5) -> list[dict]:
        vector = self._embed(query)
        results = await self._client.search(
            collection_name=COLLECTION, query_vector=vector, limit=limit
        )
        return [{"id": r.id, "score": r.score, **r.payload} for r in results]

    async def delete(self, alert_id: str) -> None:
        await self._client.delete(
            collection_name=COLLECTION,
            points_selector=PointIdsList(points=[alert_id]),
        )
