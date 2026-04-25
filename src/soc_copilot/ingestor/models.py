from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Alert:
    id: str
    title: str
    source: str
    severity: str
    raw: str
    fields: dict[str, Any] = field(default_factory=dict)
