from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from rerank.normalizer.models import NormalizedCandidate


@dataclass
class ScoreBreakdown:
    """可解释分项得分（V0 加法模型，分值有上限）。"""

    bucket_bias: float = 0.0
    match_score: float = 0.0
    price_score: float = 0.0
    quality_score: float = 0.0
    source_score: float = 0.0
    preference_bonus: float = 0.0
    risk_penalty: float = 0.0
    total_score: float = 0.0

    def to_dict(self) -> dict[str, float]:
        data = asdict(self)
        return {k: round(v, 4) for k, v in data.items()}

    @property
    def final_score(self) -> float:
        return self.total_score


@dataclass
class ScoredCandidate:
    candidate: NormalizedCandidate
    bucket: str
    bucket_reason: list[str] = field(default_factory=list)
    risk_flags: list[str] = field(default_factory=list)
    scores: ScoreBreakdown = field(default_factory=ScoreBreakdown)

    @property
    def candidate_id(self) -> str:
        return self.candidate.candidate_id

    def to_dict(self) -> dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "bucket": self.bucket,
            "bucket_reason": self.bucket_reason,
            "risk_flags": self.risk_flags,
            "scores": self.scores.to_dict(),
            "candidate": self.candidate.to_dict(),
        }


@dataclass
class ScoringResult:
    query_id: str | None
    items: list[ScoredCandidate]

    def to_dict(self) -> dict[str, Any]:
        return {
            "query_id": self.query_id,
            "items": [item.to_dict() for item in self.items],
        }
