from __future__ import annotations

import json
import uuid
from typing import Any

from .models import Alert

_SEVERITY_MAP = {
    "critical": "critical",
    "high": "high",
    "medium": "medium",
    "low": "low",
    "info": "info",
}

_WAZUH_LEVEL_MAP = {
    range(0, 4): "info",
    range(4, 7): "low",
    range(7, 10): "medium",
    range(10, 13): "high",
    range(13, 16): "critical",
}

_TITLE_MAX = 200


def _map_wazuh_level(level: int) -> str:
    for r, sev in _WAZUH_LEVEL_MAP.items():
        if level in r:
            return sev
    return "unknown"


def _flatten(data: dict, prefix: str = "") -> dict[str, Any]:
    out = {}
    for k, v in data.items():
        key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            out.update(_flatten(v, key))
        else:
            out[key] = str(v)
    return out


def normalize(data: dict | str, source: str = "manual") -> Alert:
    if isinstance(data, str):
        return _from_text(data, source)
    if isinstance(data, dict) and set(data.keys()) == {"text"}:
        return _from_text(data["text"], source)
    return _from_dict(data, source)


def _from_text(text: str, source: str) -> Alert:
    lines = [line.strip() for line in text.strip().splitlines() if line.strip()]
    title = lines[0][:_TITLE_MAX] if lines else "Unknown Alert"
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
    raw = json.dumps(data, default=str)
    fields = _flatten(data)
    severity_raw = str(
        data.get("severity")
        or data.get("level")
        or fields.get("rule.level")
        or "unknown"
    ).lower()
    if severity_raw.isdigit():
        severity = _map_wazuh_level(int(severity_raw))
    else:
        severity = _SEVERITY_MAP.get(severity_raw, "unknown")
    return Alert(
        id=str(uuid.uuid4()),
        title=title[:_TITLE_MAX],
        source=source,
        severity=severity,
        raw=raw,
        fields=fields,
    )
