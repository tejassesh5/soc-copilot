from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class TriageResult:
    verdict: str  # tp / fp / needs_review
    reasoning: str
    techniques: list[str] = field(default_factory=list)
    matched_rule_ids: list[str] = field(default_factory=list)
    suggested_action: str = "monitor"
    error: str | None = None
