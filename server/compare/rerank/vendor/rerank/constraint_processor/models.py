from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from rerank.rule_scorer.models import ScoredCandidate


@dataclass
class ConstraintAction:
    candidate_id: str
    action: str
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "action": self.action,
            "reasons": self.reasons,
        }


@dataclass
class ConstraintResult:
    query_id: str | None
    kept: list[ScoredCandidate]
    removed: list[ScoredCandidate]
    actions: list[ConstraintAction]
    rank_before: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "query_id": self.query_id,
            "kept": [item.to_dict() for item in self.kept],
            "removed": [item.to_dict() for item in self.removed],
            "actions": [action.to_dict() for action in self.actions],
            "rank_before": dict(self.rank_before),
        }
