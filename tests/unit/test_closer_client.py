import pytest
import httpx
from unittest.mock import AsyncMock, MagicMock, patch
from soc_copilot.closer.client import CloserClient, CloserUnavailable


@pytest.mark.asyncio
async def test_promote_returns_cti_id():
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"id": "cti-456", "title": "SOC finding"}
    mock_response.raise_for_status = MagicMock()
    with patch("httpx.AsyncClient") as MockHttp:
        MockHttp.return_value.__aenter__ = AsyncMock(return_value=MockHttp.return_value)
        MockHttp.return_value.__aexit__ = AsyncMock(return_value=False)
        MockHttp.return_value.post = AsyncMock(return_value=mock_response)
        client = CloserClient(base_url="http://localhost:8000")
        cti_id = await client.promote("SSH Brute Force TP", "Confirmed brute force from 192.168.1.100")
    assert cti_id == "cti-456"


@pytest.mark.asyncio
async def test_promote_raises_on_connect_error():
    with patch("httpx.AsyncClient") as MockHttp:
        MockHttp.return_value.__aenter__ = AsyncMock(return_value=MockHttp.return_value)
        MockHttp.return_value.__aexit__ = AsyncMock(return_value=False)
        MockHttp.return_value.post = AsyncMock(
            side_effect=httpx.ConnectError("connection refused")
        )
        client = CloserClient(base_url="http://localhost:8000")
        with pytest.raises(CloserUnavailable):
            await client.promote("title", "body")
