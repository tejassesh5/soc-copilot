import pytest
from unittest.mock import patch, MagicMock
from soc_copilot.triager.gateway import LLMGateway, GatewayError


def test_gateway_uses_gemini_when_key_set():
    with patch("soc_copilot.triager.gateway.genai") as mock_genai:
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = MagicMock(text='{"verdict": "tp"}')
        mock_genai.Client.return_value = mock_client
        gw = LLMGateway(gemini_api_key="g-key", groq_api_key="")
        result = gw.complete("test prompt")
    assert result == '{"verdict": "tp"}'


def test_gateway_falls_back_to_groq_on_gemini_failure():
    with patch("soc_copilot.triager.gateway.genai") as mock_genai, \
         patch("soc_copilot.triager.gateway.Groq") as MockGroq:
        mock_gemini_client = MagicMock()
        mock_gemini_client.models.generate_content.side_effect = Exception("quota exceeded")
        mock_genai.Client.return_value = mock_gemini_client
        mock_groq_response = MagicMock()
        mock_groq_response.choices[0].message.content = '{"verdict": "fp"}'
        MockGroq.return_value.chat.completions.create.return_value = mock_groq_response
        gw = LLMGateway(gemini_api_key="g-key", groq_api_key="gr-key")
        result = gw.complete("test prompt")
    assert result == '{"verdict": "fp"}'


def test_gateway_raises_when_both_fail():
    with patch("soc_copilot.triager.gateway.genai") as mock_genai, \
         patch("soc_copilot.triager.gateway.Groq") as MockGroq:
        mock_genai.Client.return_value.models.generate_content.side_effect = Exception("down")
        MockGroq.return_value.chat.completions.create.side_effect = Exception("down")
        gw = LLMGateway(gemini_api_key="g-key", groq_api_key="gr-key")
        with pytest.raises(GatewayError):
            gw.complete("test prompt")


def test_gateway_skips_gemini_when_no_key():
    with patch("soc_copilot.triager.gateway.Groq") as MockGroq:
        mock_groq_response = MagicMock()
        mock_groq_response.choices[0].message.content = "groq result"
        MockGroq.return_value.chat.completions.create.return_value = mock_groq_response
        gw = LLMGateway(gemini_api_key="", groq_api_key="gr-key")
        result = gw.complete("test prompt")
    assert result == "groq result"
