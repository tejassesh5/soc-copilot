import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from soc_copilot.enricher.store import AlertStore


@pytest.mark.asyncio
async def test_ensure_collection_creates_if_missing():
    with patch("soc_copilot.enricher.store.AsyncQdrantClient") as MockClient:
        mock = AsyncMock()
        mock.get_collections.return_value = MagicMock(collections=[])
        MockClient.return_value = mock
        store = AlertStore()
        await store.ensure_collection()
        mock.create_collection.assert_awaited_once()


@pytest.mark.asyncio
async def test_ensure_collection_skips_if_exists():
    with patch("soc_copilot.enricher.store.AsyncQdrantClient") as MockClient:
        mock = AsyncMock()
        existing = MagicMock()
        existing.name = "soc_alerts"
        mock.get_collections.return_value = MagicMock(collections=[existing])
        MockClient.return_value = mock
        store = AlertStore()
        await store.ensure_collection()
        mock.create_collection.assert_not_awaited()


@pytest.mark.asyncio
async def test_upsert_embeds_and_stores():
    with patch("soc_copilot.enricher.store.AsyncQdrantClient") as MockClient:
        mock = AsyncMock()
        MockClient.return_value = mock
        store = AlertStore()
        store._encoder = MagicMock()
        store._encoder.encode.return_value = [0.1] * 384
        await store.upsert("alert-id-1", "brute force SSH", {"title": "Brute Force"})
        mock.upsert.assert_awaited_once()


@pytest.mark.asyncio
async def test_search_returns_list():
    with patch("soc_copilot.enricher.store.AsyncQdrantClient") as MockClient:
        mock = AsyncMock()
        hit = MagicMock()
        hit.id = "alert-id-1"
        hit.score = 0.92
        hit.payload = {"title": "Brute Force", "severity": "high"}
        mock.search.return_value = [hit]
        MockClient.return_value = mock
        store = AlertStore()
        store._encoder = MagicMock()
        store._encoder.encode.return_value = [0.1] * 384
        results = await store.search("brute force login", limit=3)
        assert len(results) == 1
        assert results[0]["score"] == 0.92


@pytest.mark.asyncio
async def test_delete_calls_client_delete():
    with patch("soc_copilot.enricher.store.AsyncQdrantClient") as MockClient:
        mock = AsyncMock()
        MockClient.return_value = mock
        store = AlertStore()
        await store.delete("alert-id-1")
        mock.delete.assert_awaited_once()
