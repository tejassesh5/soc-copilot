from __future__ import annotations

import json
import uuid

from .models import Alert

_SEVERITY_MAP = {
    "critical": "critical",
    "high": "high",
    "medium": "medium",
    "low": "low",
    "info": "info",
}


def normalize(data: dict | str, source: str = "manual") -> Alert:
    if isinstance(data, str):
        return _from_text(data, source)
    if isinstance(data, dict) and set(data.keys()) == {"text"}:
        return _from_text(data["text"], source)
    return _from_dict(data, source)


def _from_text(text: str, source: str) -> Alert:
    lines = [l.strip() for l in text.strip().splitlines() if l.strip()]
    title = lines[0][:200] if lines else "Unknown Alert"
    return Alert(
        id=str(uuid.uuid4()),
        title=title,
        source=source,
        severity="unknown",
        raw=text,
        fields={},
    )


def _from_dict(data: dict, source: str) -> Alert:
    title = str(
        data.get("title")
        or data.get("name")
        or data.get("rule_name")
        or data.get("alert")
        or data.get("message")
        or "Unknown Alert"
    )
    severity_raw = str(data.get("severity") or data.get("level") or "unknown").lower()
    severity = _SEVERITY_MAP.get(severity_raw, "unknown")
    raw = json.dumps(data, default=str)
    fields = {k: str(v) for k, v in data.items()}
    return Alert(
        id=str(uuid.uuid4()),
        title=title[:200],
        source=source,
        severity=severity,
        raw=raw,
        fields=fields,
    )
