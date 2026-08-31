from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# V0 语义分桶（与 response schema 对齐）
BUCKET_EXACT_MATCH = "exact_match"
BUCKET_NEAR_MATCH = "near_match"
BUCKET_ALTERNATIVE = "alternative"
BUCKET_FILTERED_OUT = "filtered_out"

BUCKET_ORDER = (BUCKET_EXACT_MATCH, BUCKET_NEAR_MATCH, BUCKET_ALTERNATIVE)

NEW_CONDITIONS = frozenset({"new", "全新"})
USED_CONDITIONS = frozenset({"used", "二手", "refurbished", "官方翻新", "like_new"})


@dataclass
class QueryContext:
    """分桶用 query 视图（可由 NormalizedQuery 或原始 dict 构建）。"""

    query_id: str | None = None
    ocr_text: str | None = None
    query_category: str | None = None
    internal_category_id: str | None = None
    brand: str | None = None
    model: str | None = None
    attrs: dict[str, Any] = field(default_factory=dict)
    gtin: str | None = None
    mpn: str | None = None


@dataclass
class BucketConfig:
    """分桶阈值（V0 以结构化匹配为主，图像/文本仅作辅助证据）。"""

    model_partial_ratio: float = 0.50
    min_evidence_text_similar: float = 0.22
    min_evidence_image_sim: float = 0.35
    near_match_min_image_sim: float = 0.45
    alternative_min_text_similar: float = 0.28
    alternative_min_image_sim: float = 0.40


@dataclass
class BucketAssignment:
    candidate_id: str
    bucket: str
    bucket_reason: list[str] = field(default_factory=list)
    risk_flags: list[str] = field(default_factory=list)
    signals: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "bucket": self.bucket,
            "bucket_reason": self.bucket_reason,
            "risk_flags": self.risk_flags,
            "signals": self.signals,
        }


@dataclass
class BucketingResult:
    query_id: str | None
    assignments: list[BucketAssignment]
    buckets: dict[str, list[BucketAssignment]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "query_id": self.query_id,
            "assignments": [a.to_dict() for a in self.assignments],
            "buckets": {
                name: [a.to_dict() for a in items]
                for name, items in self.buckets.items()
            },
        }

    def assignment_map(self) -> dict[str, BucketAssignment]:
        return {a.candidate_id: a for a in self.assignments}
