from __future__ import annotations

from typing import Any

from rerank.bucket_assigner.models import BucketAssignment
from rerank.feature_exporter import _flatten
from rerank.rule_scorer.models import ScoredCandidate


def feature_row_from_scored_candidate(
    item: ScoredCandidate,
    assignment: BucketAssignment | None,
) -> dict[str, Any]:
    c = item.candidate
    row: dict[str, Any] = {
        "request_id": None,
        "query_id": None,
        "candidate_id": item.candidate_id,
        "bucket": item.bucket,
        "bucket_reason": list(item.bucket_reason),
        "risk_flags": list(item.risk_flags),
        "filtered": False,
        "rank_before_constraints": None,
        "rank_after_constraints": None,
        "title": c.title,
        "brand": c.brand,
        "model": c.model,
        "internal_category_id": c.internal_category_id,
        "platform": c.platform,
        "stock_status": c.stock_status,
        "original_price": c.original_price,
        "coupon_price": c.coupon_price,
        "shipping_fee": c.shipping_fee,
        "final_price": c.final_price,
        "currency": c.currency,
        "rating": c.rating,
        "review_count": c.review_count,
        "sales": c.sales,
        "seller_score": c.seller_score,
        "is_self_operated": c.is_self_operated,
        "is_official_store": c.is_official_store,
        "image_similarity": c.image_similarity,
        "recall_score": c.recall_score,
        "recall_source": c.recall_source,
    }
    row.update(_flatten("signal", assignment.signals if assignment else {}))
    row.update(_flatten("score", item.scores.to_dict()))
    return row
