from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from typing import Any


class EvidenceError(ValueError):
    """Invalid evidence with a stable layer and actionable location."""

    def __init__(self, layer: str, reason: str, **context: Any):
        self.layer, self.reason, self.context = layer, reason, context
        super().__init__(f"{layer}: {reason}; {context}")


def canonical_hash(value: Any) -> str:
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Experiment:
    item_id: str
    lane: str
    round_number: int
    mechanism: str
    hypothesis: str
    falsifier: str
    formula: str
    formula_key: str
    sources: tuple[str, ...]
    timing: str
    universe: str
    comparison: str
    historical_delta: str
    holding_sessions: int
    minimum_effect: float
    max_volatility_increment: float
    max_drawdown_increment: float
    evidence_stage: str = "exploratory"
    decision_time: str = '23:59'
    execution_time: str = '09:30'
    timezone: str = 'Asia/Shanghai'

    def __post_init__(self):
        for name, value in asdict(self).items():
            if isinstance(value, str) and not value.strip():
                raise EvidenceError("design", "missing experiment field", field=name)
        if not self.sources or self.holding_sessions <= 0 or self.round_number <= 0:
            raise EvidenceError("design", "invalid experiment scope", item_id=self.item_id)
        if self.evidence_stage not in {"exploratory", "confirmatory"}:
            raise EvidenceError("design", "unknown evidence stage", stage=self.evidence_stage)
        from .admission import DecisionClock
        DecisionClock(self.decision_time, self.execution_time, self.timezone)

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def design_hash(self) -> str:
        return canonical_hash(self.to_dict())


def validate_campaign(experiments: list[Experiment], *, minimum=15, maximum=25) -> dict:
    if not minimum <= len(experiments) <= maximum:
        raise EvidenceError("design", "round quota outside declared range", actual=len(experiments))
    for key in ("item_id", "mechanism", "formula_key"):
        values = [getattr(e, key) for e in experiments]
        if len(values) != len(set(values)):
            raise EvidenceError("design", "duplicate independent study identity", field=key)
    if len({(e.lane, e.round_number) for e in experiments}) != 1:
        raise EvidenceError("design", "one campaign must belong to one lane and round")
    return {"count": len(experiments), "hash": canonical_hash([e.to_dict() for e in experiments]),
            "semantic_independence": "requires primary research review; identity check alone is insufficient"}
