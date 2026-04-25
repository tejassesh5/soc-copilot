import pytest
import httpx
from unittest.mock import AsyncMock, MagicMock, patch
from soc_copilot.enricher.rule_client import RuleClient


@pytest.mark.asyncio
async def test_fetch_rules_returns_list():
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = [
        {"id": "r1", "title": "Brute Force", "rule_type": "sigma", "attack_techniques": ["T1110"]},
        {"id": "r2", "title": "Lateral Movement", "rule_type": "sigma", "attack_techniques": ["T1021"]},
    ]
    mock_response.raise_for_status = MagicMock()
    with patch("httpx.AsyncClient") as MockHttp:
        MockHttp.return_value.__aenter__ = AsyncMock(return_value=MockHttp.return_value)
        MockHttp.return_value.__aexit__ = AsyncMock(return_value=False)
        MockHttp.return_value.get = AsyncMock(return_value=mock_response)
        client = RuleClient(base_url="http://localhost:8000")
        rules = await client.fetch_rules()
    assert len(rules) == 2
    assert rules[0]["id"] == "r1"


@pytest.mark.asyncio
async def test_fetch_rules_returns_empty_on_connection_error():
    with patch("httpx.AsyncClient") as MockHttp:
        MockHttp.return_value.__aenter__ = AsyncMock(return_value=MockHttp.return_value)
        MockHttp.return_value.__aexit__ = AsyncMock(return_value=False)
        MockHttp.return_value.get = AsyncMock(
            side_effect=httpx.ConnectError("refused")
        )
        client = RuleClient(base_url="http://localhost:8000")
        rules = await client.fetch_rules()
    assert rules == []


@pytest.mark.asyncio
async def test_fetch_rules_returns_empty_on_timeout():
    with patch("httpx.AsyncClient") as MockHttp:
        MockHttp.return_value.__aenter__ = AsyncMock(return_value=MockHttp.return_value)
        MockHttp.return_value.__aexit__ = AsyncMock(return_value=False)
        MockHttp.return_value.get = AsyncMock(
            side_effect=httpx.ReadTimeout("timeout")
        )
        client = RuleClient(base_url="http://localhost:8000")
        rules = await client.fetch_rules()
    assert rules == []
