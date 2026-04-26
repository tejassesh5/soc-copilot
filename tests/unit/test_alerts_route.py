import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, MagicMock
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from soc_copilot.api.app import create_app
from soc_copilot.api.deps import get_db
from soc_copilot.db import Base


@pytest.fixture
def app():
    test_app = create_app()
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_db():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with factory() as session:
            yield session

    test_app.dependency_overrides[get_db] = override_db
    return test_app


@pytest.mark.asyncio
async def test_list_alerts_empty(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await c.get("/api/alerts")
    assert r.status_code == 200
    assert r.json() == []


@pytest.mark.asyncio
async def test_ingest_json_alert(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await c.post("/api/alerts", json={
            "title": "Brute Force",
            "severity": "high",
            "source_ip": "192.168.1.100",
        })
    assert r.status_code == 200
    data = r.json()
    assert data["title"] == "Brute Force"
    assert data["severity"] == "high"
    assert data["triaged"] is False


@pytest.mark.asyncio
async def test_ingest_text_alert(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await c.post("/api/alerts", json={"text": "Suspicious process execution on host-01"})
    assert r.status_code == 200
    data = r.json()
    assert "Suspicious process" in data["title"]


@pytest.mark.asyncio
async def test_get_alert_not_found(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await c.get("/api/alerts/nonexistent-id")
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_delete_alert(app):
    mock_store = MagicMock()
    mock_store.upsert = AsyncMock()
    mock_store.delete = AsyncMock()
    app.state.vector_store = mock_store
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        create_r = await c.post("/api/alerts", json={"title": "Alert to delete", "severity": "low"})
        alert_id = create_r.json()["id"]
        del_r = await c.delete(f"/api/alerts/{alert_id}")
    assert del_r.status_code == 200
    mock_store.delete.assert_awaited_once()
