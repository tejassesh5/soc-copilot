import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, MagicMock, patch
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from soc_copilot.api.app import create_app
from soc_copilot.api.deps import get_db
from soc_copilot.db import Base, AlertRecord
from soc_copilot.triager.models import TriageResult


@pytest.fixture
async def app_with_alert():
    test_app = create_app()
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_db():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with factory() as session:
            yield session

    test_app.dependency_overrides[get_db] = override_db

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with factory() as session:
        a = AlertRecord(
            id="test-alert",
            title="Brute Force",
            source="webhook",
            severity="high",
            raw="Multiple failed SSH logins from 192.168.1.100",
        )
        session.add(a)
        await session.commit()
    return test_app


@pytest.mark.asyncio
async def test_triage_alert_creates_record(app_with_alert):
    app = app_with_alert
    fake_result = TriageResult(
        verdict="tp",
        reasoning="Brute force confirmed",
        techniques=["T1110"],
        matched_rule_ids=["r1"],
        suggested_action="escalate",
    )
    with patch("soc_copilot.api.routes.triage.TriageEngine") as MockEngine:
        MockEngine.return_value.triage = AsyncMock(return_value=fake_result)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            r = await c.post("/api/alerts/test-alert/triage")
    assert r.status_code == 200
    data = r.json()
    assert data["verdict"] == "tp"
    assert "T1110" in data["techniques"]
    assert data["suggested_action"] == "escalate"


@pytest.mark.asyncio
async def test_triage_alert_not_found(app_with_alert):
    async with AsyncClient(transport=ASGITransport(app=app_with_alert), base_url="http://test") as c:
        r = await c.post("/api/alerts/nonexistent/triage")
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_confirm_tp_promotes_to_forge(app_with_alert):
    app = app_with_alert
    fake_result = TriageResult(verdict="tp", reasoning="confirmed", techniques=["T1110"],
                               matched_rule_ids=[], suggested_action="escalate")
    with patch("soc_copilot.api.routes.triage.TriageEngine") as MockEngine:
        MockEngine.return_value.triage = AsyncMock(return_value=fake_result)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            await c.post("/api/alerts/test-alert/triage")

    with patch("soc_copilot.api.routes.triage.CloserClient") as MockCloser:
        MockCloser.return_value.promote = AsyncMock(return_value="cti-789")
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            r = await c.post("/api/alerts/test-alert/confirm", json={"verdict": "tp"})
    assert r.status_code == 200
    data = r.json()
    assert data["confirmed"] is True
    assert data["confirmed_cti_id"] == "cti-789"


@pytest.mark.asyncio
async def test_confirm_fp_does_not_promote(app_with_alert):
    app = app_with_alert
    fake_result = TriageResult(verdict="fp", reasoning="false alarm", techniques=[],
                               matched_rule_ids=[], suggested_action="close")
    with patch("soc_copilot.api.routes.triage.TriageEngine") as MockEngine:
        MockEngine.return_value.triage = AsyncMock(return_value=fake_result)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            await c.post("/api/alerts/test-alert/triage")

    with patch("soc_copilot.api.routes.triage.CloserClient") as MockCloser:
        MockCloser.return_value.promote = AsyncMock(return_value="cti-xxx")
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            r = await c.post("/api/alerts/test-alert/confirm", json={"verdict": "fp"})
    assert r.status_code == 200
    data = r.json()
    assert data["confirmed"] is True
    assert data["confirmed_cti_id"] is None
    MockCloser.return_value.promote.assert_not_awaited()


@pytest.mark.asyncio
async def test_confirm_already_confirmed_returns_409(app_with_alert):
    app = app_with_alert
    fake_result = TriageResult(verdict="tp", reasoning="r", techniques=[], matched_rule_ids=[], suggested_action="escalate")
    with patch("soc_copilot.api.routes.triage.TriageEngine") as MockEngine:
        MockEngine.return_value.triage = AsyncMock(return_value=fake_result)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            await c.post("/api/alerts/test-alert/triage")
    with patch("soc_copilot.api.routes.triage.CloserClient") as MockCloser:
        MockCloser.return_value.promote = AsyncMock(return_value="cti-1")
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            await c.post("/api/alerts/test-alert/confirm", json={"verdict": "tp"})
            r = await c.post("/api/alerts/test-alert/confirm", json={"verdict": "tp"})
    assert r.status_code == 409


@pytest.mark.asyncio
async def test_confirm_forge_unavailable_returns_503(app_with_alert):
    app = app_with_alert
    from soc_copilot.closer.client import CloserUnavailable
    fake_result = TriageResult(verdict="tp", reasoning="r", techniques=[], matched_rule_ids=[], suggested_action="escalate")
    with patch("soc_copilot.api.routes.triage.TriageEngine") as MockEngine:
        MockEngine.return_value.triage = AsyncMock(return_value=fake_result)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            await c.post("/api/alerts/test-alert/triage")
    with patch("soc_copilot.api.routes.triage.CloserClient") as MockCloser:
        MockCloser.return_value.promote = AsyncMock(side_effect=CloserUnavailable("down"))
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            r = await c.post("/api/alerts/test-alert/confirm", json={"verdict": "tp"})
    assert r.status_code == 503
