from __future__ import annotations

import structlog
from google import genai
from groq import Groq

log = structlog.get_logger()

GEMINI_MODEL = "gemini-2.0-flash"
GROQ_MODEL = "llama-3.3-70b-versatile"


class GatewayError(Exception):
    pass


class LLMGateway:
    def __init__(self, gemini_api_key: str, groq_api_key: str) -> None:
        self._gemini_key = gemini_api_key
        self._groq_key = groq_api_key

    def complete(self, prompt: str) -> str:
        if self._gemini_key:
            try:
                return self._call_gemini(prompt)
            except Exception as e:
                log.warning("gateway.gemini_failed", error=str(e))

        if self._groq_key:
            try:
                return self._call_groq(prompt)
            except Exception as e:
                log.warning("gateway.groq_failed", error=str(e))

        raise GatewayError("All LLM providers failed or no API keys configured")

    def _call_gemini(self, prompt: str) -> str:
        client = genai.Client(api_key=self._gemini_key)
        response = client.models.generate_content(model=GEMINI_MODEL, contents=prompt)
        return response.text

    def _call_groq(self, prompt: str) -> str:
        client = Groq(api_key=self._groq_key)
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.choices[0].message.content


def strip_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    return text.strip()
