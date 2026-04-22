import pytest
from soc_copilot.db import Base, AlertRecord, TriageRecord, init_db


@pytest.mark.asyncio
async def test_init_db_creates_tables():
    factory = await init_db("sqlite+aiosqlite:///:memory:")
    async with factory() as session:
        result = await session.execute(
            __import__("sqlalchemy").text("SELECT name FROM sqlite_master WHERE type='table'")
        )
        tables = {row[0] for row in result}
    assert "alerts" in tables
    assert "triage_records" in tables


@pytest.mark.asyncio
async def test_alert_record_defaults():
    factory = await init_db("sqlite+aiosqlite:///:memory:")
    async with factory() as session:
        a = AlertRecord(
            id="test-id",
            title="Brute Force Alert",
            raw="raw alert text",
        )
        session.add(a)
        await session.commit()
        await session.refresh(a)
    assert a.triaged is False
    assert a.severity == "unknown"
    assert a.source == "manual"
    assert a.created_at is not None


@pytest.mark.asyncio
async def test_triage_record_defaults():
    factory = await init_db("sqlite+aiosqlite:///:memory:")
    async with factory() as session:
        a = AlertRecord(id="aid", title="Alert", raw="raw")
        session.add(a)
        t = TriageRecord(
            id="tid",
            alert_id="aid",
            verdict="tp",
            reasoning="Confirmed malicious",
            suggested_action="escalate",
        )
        session.add(t)
        await session.commit()
        await session.refresh(t)
    assert t.confirmed is False
    assert t.confirmed_cti_id is None
    assert t.techniques == []
    assert t.matched_rule_ids == []
