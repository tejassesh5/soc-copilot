from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class Alert:
    id: str
    title: str
    source: str
    severity: str
    raw: str
    fields: dict[str, str] = field(default_factory=dict)
