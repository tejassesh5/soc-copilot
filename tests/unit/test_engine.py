import pytest
import json
from unittest.mock import AsyncMock, MagicMock
from soc_copilot.triager.engine import TriageEngine
from soc_copilot.triager.models import TriageResult
from soc_copilot.triager.gateway import LLMGateway
from soc_copilot.ingestor.models import Alert


def _make_alert(raw: str = "brute force detected") -> Alert:
    return Alert(id="test-id", title="Test Alert", source="webhook",
                 severity="high", raw=raw, fields={})


def _make_gateway(response: str) -> LLMGateway:
    gw = MagicMock(spec=LLMGateway)
    gw.complete.return_value = response
    return gw


def _make_store(hits: list[dict]):
    store = MagicMock()
    store.search = AsyncMock(return_value=hits)
    return store


def _make_rule_client(rules: list[dict]):
    client = MagicMock()
    client.fetch_rules = AsyncMock(return_value=rules)
    return client


TP_RESPONSE = json.dumps({
    "verdict": "tp",
    "reasoning": "Multiple failed SSH attempts from single IP indicates brute force",
    "techniques": ["T1110"],
    "matched_rule_ids": ["r1"],
    "suggested_action": "escalate",
})

FP_RESPONSE = json.dumps({
    "verdict": "fp",
    "reasoning": "Scheduled backup job, not malicious",
    "techniques": [],
    "matched_rule_ids": [],
    "suggested_action": "close",
})


@pytest.mark.asyncio
async def test_triage_returns_tp_result():
    store = _make_store([{"title": "Prior SSH brute force", "score": 0.9}])
    rule_client = _make_rule_client([{"id": "r1", "title": "SSH Brute Force", "content": "..."}])
    gw = _make_gateway(TP_RESPONSE)
    engine = TriageEngine(store=store, rule_client=rule_client, gateway=gw)
    result = await engine.triage(_make_alert())
    assert isinstance(result, TriageResult)
    assert result.verdict == "tp"
    assert "T1110" in result.techniques
    assert result.suggested_action == "escalate"


@pytest.mark.asyncio
async def test_triage_returns_fp_result():
    store = _make_store([])
    rule_client = _make_rule_client([])
    gw = _make_gateway(FP_RESPONSE)
    engine = TriageEngine(store=store, rule_client=rule_client, gateway=gw)
    result = await engine.triage(_make_alert("backup job completed"))
    assert result.verdict == "fp"
    assert result.suggested_action == "close"


@pytest.mark.asyncio
async def test_triage_no_store_skips_similar_search():
    rule_client = _make_rule_client([])
    gw = _make_gateway(TP_RESPONSE)
    engine = TriageEngine(store=None, rule_client=rule_client, gateway=gw)
    result = await engine.triage(_make_alert())
    assert result.verdict == "tp"


@pytest.mark.asyncio
async def test_triage_llm_json_error_returns_needs_review():
    store = _make_store([])
    rule_client = _make_rule_client([])
    gw = _make_gateway("not valid json")
    engine = TriageEngine(store=store, rule_client=rule_client, gateway=gw)
    result = await engine.triage(_make_alert())
    assert result.verdict == "needs_review"
    assert result.error is not None


@pytest.mark.asyncio
async def test_triage_gateway_error_returns_needs_review():
    from soc_copilot.triager.gateway import GatewayError
    store = _make_store([])
    rule_client = _make_rule_client([])
    gw = MagicMock(spec=LLMGateway)
    gw.complete.side_effect = GatewayError("all providers down")
    engine = TriageEngine(store=store, rule_client=rule_client, gateway=gw)
    result = await engine.triage(_make_alert())
    assert result.verdict == "needs_review"
    assert result.error is not None
