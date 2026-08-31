from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from rerank.bucket_assigner.models import (
    BUCKET_ALTERNATIVE,
    BUCKET_EXACT_MATCH,
    BUCKET_FILTERED_OUT,
    BUCKET_NEAR_MATCH,
    BucketingResult,
)
from rerank.config_defaults import DEFAULT_SUSPICIOUS_PRICE_RATIO
from rerank.normalizer.models import NormalizedCandidate
from rerank.rule_scorer.models import ScoreBreakdown, ScoredCandidate, ScoringResult

# 各分项分值上限（与用户 V0 表一致）
MAX_BUCKET_BIAS = 40.0
MAX_MATCH = 50.0
MAX_PRICE = 15.0
MAX_QUALITY = 12.0
MAX_SOURCE = 8.0
MAX_RISK = 30.0

DEFAULT_BUCKET_BIAS: dict[str, float] = {
    BUCKET_EXACT_MATCH: 40.0,
    BUCKET_NEAR_MATCH: 25.0,
    BUCKET_ALTERNATIVE: 10.0,
    BUCKET_FILTERED_OUT: 0.0,
}

# 兼容旧导出名
BUCKET_BIAS = DEFAULT_BUCKET_BIAS

RISK_FLAG_PENALTY: dict[str, float] = {
    "risk_category_conflict": 30.0,
    "risk_condition_mismatch": 22.0,
    "risk_model_conflict": 18.0,
    "risk_brand_conflict": 16.0,
    "risk_spec_conflict": 14.0,
    "risk_storage_conflict": 12.0,
    "risk_color_mismatch": 8.0,
    "risk_version_mismatch": 6.0,
    "risk_no_match_evidence": 12.0,
    "risk_low_image_similarity": 5.0,
}

RECALL_CHANNEL_BONUS: dict[str, float] = {
    "barcode_recall": 1.5,
    "category_rules": 3.2,
    "keyword": 2.8,
    "home_keyword": 2.5,
    "category": 2.2,
    "rule_expand": 2.0,
    "text_recall": 2.4,
    "vector_recall": 0.8,
    "vector": 0.8,
    "rule_recall": 0.4,
    "multi_recall": 0.3,
}


@dataclass
class ScorerConfig:
    bucket_bias: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_BUCKET_BIAS))
    max_match: float = MAX_MATCH
    max_price: float = MAX_PRICE
    max_quality: float = MAX_QUALITY
    max_source: float = MAX_SOURCE
    max_risk: float = MAX_RISK
    suspicious_price_ratio: float = DEFAULT_SUSPICIOUS_PRICE_RATIO
    prefer_low_price_bonus: float = 2.5
    prefer_high_rating_multiplier: float = 1.25
    prefer_self_operated_bonus: float = 1.5
    prefer_official_store_bonus: float = 1.0


def _pref_bool(preferences: dict[str, Any] | None, key: str) -> bool:
    if not preferences:
        return False
    return bool(preferences.get(key))


def _review_count_log_relative(
    candidate: NormalizedCandidate,
    all_candidates: list[NormalizedCandidate],
) -> float:
    """候选集内 log1p 相对分：评论越多越高，[0, 1]。"""
    counts = [
        c.review_count
        for c in all_candidates
        if c.review_count is not None and c.review_count > 0
    ]
    if not counts or candidate.review_count is None or candidate.review_count <= 0:
        return 0.0
    log_values = [math.log1p(n) for n in counts]
    lo, hi = min(log_values), max(log_values)
    cand_log = math.log1p(candidate.review_count)
    if hi <= lo:
        return 1.0
    return (cand_log - lo) / (hi - lo)


class RuleScorer:
    """V0 规则打分：在 bucket 已确定前提下，输出可解释分项与 final_score。

    final_score = bucket_bias + match + price + quality + source - risk_penalty
    """

    def __init__(self, config: ScorerConfig | None = None) -> None:
        self.config = config or ScorerConfig()

    @staticmethod
    def _clamp(value: float, low: float = 0.0, high: float | None = None) -> float:
        if high is not None:
            return max(low, min(high, value))
        return max(low, value)

    def _bucket_bias(self, bucket: str) -> float:
        return min(
            self.config.bucket_bias.get(bucket, 0.0),
            MAX_BUCKET_BIAS,
        )

    def _match_score(self, bucket: str, signals: dict) -> float:
        if bucket == BUCKET_FILTERED_OUT:
            return 0.0

        score = 0.0
        brand = signals.get("brand_match")
        model = signals.get("model_match")
        if brand == "exact":
            score += 12.0
        elif brand == "partial":
            score += 6.0
        if model == "exact":
            score += 14.0
        elif model == "partial":
            score += 8.0
        if signals.get("barcode_match"):
            score += 12.0

        storage = signals.get("storage_match")
        if storage == "exact":
            score += 6.0
        elif storage == "missing_query":
            score += 3.0
        elif storage == "diff":
            score -= 4.0

        color = signals.get("color_match")
        if color == "exact":
            score += 4.0
        elif color == "missing_query":
            score += 2.0

        score += 4.0 * float(signals.get("spec_overlap") or 0.0)

        if bucket == BUCKET_NEAR_MATCH:
            score *= 0.88
        elif bucket == BUCKET_ALTERNATIVE:
            score *= 0.55

        return self._clamp(score, 0.0, self.config.max_match)

    def _price_score(
        self,
        candidates: list[NormalizedCandidate],
        candidate: NormalizedCandidate,
        preferences: dict[str, Any] | None,
    ) -> float:
        if candidate.final_price <= 0:
            return 0.0

        prices = sorted(c.final_price for c in candidates if c.final_price > 0)
        if not prices:
            return 0.0

        min_p, max_p = prices[0], prices[-1]
        if max_p <= min_p:
            base = self.config.max_price * 0.85
        else:
            # 同类比价：越低越好，但保留底线分避免“免费”误导
            ratio = 1.0 - (candidate.final_price - min_p) / (max_p - min_p)
            base = ratio * self.config.max_price

        if candidate.stock_status == "in_stock":
            base += 1.0

        return self._clamp(base, 0.0, self.config.max_price)

    def _quality_score(
        self,
        candidate: NormalizedCandidate,
        all_candidates: list[NormalizedCandidate],
        preferences: dict[str, Any] | None,
    ) -> float:
        rating_mult = (
            self.config.prefer_high_rating_multiplier
            if _pref_bool(preferences, "prefer_high_rating")
            else 1.0
        )
        score = 0.0
        if candidate.rating is not None:
            score += (candidate.rating / 5.0) * 4.0 * rating_mult
        if candidate.seller_score is not None:
            score += (candidate.seller_score / 5.0) * 3.0
        review_rel = _review_count_log_relative(candidate, all_candidates)
        if review_rel > 0:
            score += review_rel * 2.0
        if candidate.is_self_operated:
            score += 2.0
            if _pref_bool(preferences, "prefer_self_operated"):
                score += self.config.prefer_self_operated_bonus
        if candidate.is_official_store and _pref_bool(preferences, "prefer_official_store"):
            score += self.config.prefer_official_store_bonus
        if candidate.sales is not None:
            score += min(candidate.sales / 50000.0, 1.0) * 1.0
        if score == 0.0:
            score = self.config.max_quality * 0.35
        return self._clamp(score, 0.0, self.config.max_quality)

    def _preference_bonus(
        self,
        candidate: NormalizedCandidate,
        all_candidates: list[NormalizedCandidate],
        preferences: dict[str, Any] | None,
    ) -> float:
        if not preferences:
            return 0.0

        if not _pref_bool(preferences, "prefer_low_price"):
            return 0.0

        prices = sorted(c.final_price for c in all_candidates if c.final_price > 0)
        if not prices or candidate.final_price <= 0:
            return 0.0

        min_p, max_p = prices[0], prices[-1]
        if max_p > min_p:
            relative = 1.0 - (candidate.final_price - min_p) / (max_p - min_p)
            return relative * self.config.prefer_low_price_bonus
        return self.config.prefer_low_price_bonus * 0.6

    def _source_score(self, candidate: NormalizedCandidate) -> float:
        score = 0.0
        recall = candidate.recall_score
        if recall is not None and recall >= 0:
            score += min(float(recall), 1.0) * 3.0
        if candidate.image_similarity is not None:
            score += min(float(candidate.image_similarity), 1.0) * 4.0
        channel = (candidate.recall_source or "").lower()
        score += RECALL_CHANNEL_BONUS.get(channel, 0.0)
        return self._clamp(score, 0.0, self.config.max_source)

    def _risk_penalty(
        self,
        signals: dict,
        risk_flags: list[str],
        candidate: NormalizedCandidate,
        all_candidates: list[NormalizedCandidate],
    ) -> float:
        penalty = 0.0
        for flag in risk_flags:
            penalty = max(penalty, RISK_FLAG_PENALTY.get(flag, 0.0))

        if signals.get("spec_conflict"):
            penalty = max(penalty, 14.0)
        if signals.get("condition_match") == "conflict":
            penalty = max(penalty, 22.0)
        if signals.get("storage_match") == "diff":
            penalty = max(penalty, 12.0)
        if signals.get("color_match") == "diff":
            penalty = max(penalty, 8.0)

        # 异常低价：显著低于候选集中位价（疑似引流/错误报价）
        prices = sorted(c.final_price for c in all_candidates if c.final_price > 0)
        if len(prices) >= 2 and candidate.final_price > 0:
            median_p = prices[len(prices) // 2]
            if candidate.final_price < median_p * self.config.suspicious_price_ratio:
                penalty = max(penalty, 18.0)

        if candidate.stock_status == "out_of_stock":
            penalty = max(penalty, 6.0)

        return self._clamp(penalty, 0.0, self.config.max_risk)

    def score_one(
        self,
        candidate: NormalizedCandidate,
        bucket: str,
        bucket_reason: list[str],
        signals: dict,
        risk_flags: list[str],
        all_candidates: list[NormalizedCandidate],
        *,
        preferences: dict[str, Any] | None = None,
    ) -> ScoredCandidate:
        breakdown = ScoreBreakdown(
            bucket_bias=self._bucket_bias(bucket),
            match_score=self._match_score(bucket, signals),
            price_score=self._price_score(all_candidates, candidate, preferences),
            quality_score=self._quality_score(candidate, all_candidates, preferences),
            source_score=self._source_score(candidate),
            risk_penalty=self._risk_penalty(signals, risk_flags, candidate, all_candidates),
        )
        breakdown.preference_bonus = self._preference_bonus(
            candidate,
            all_candidates,
            preferences,
        )
        breakdown.total_score = self._clamp(
            breakdown.bucket_bias
            + breakdown.match_score
            + breakdown.price_score
            + breakdown.quality_score
            + breakdown.source_score
            + breakdown.preference_bonus
            - breakdown.risk_penalty
        )

        return ScoredCandidate(
            candidate=candidate,
            bucket=bucket,
            bucket_reason=bucket_reason,
            risk_flags=list(risk_flags),
            scores=breakdown,
        )

    def score(
        self,
        candidates: list[NormalizedCandidate],
        bucketing: BucketingResult,
        *,
        preferences: dict[str, Any] | None = None,
    ) -> ScoringResult:
        assignment_map = bucketing.assignment_map()
        scored: list[ScoredCandidate] = []
        for candidate in candidates:
            assignment = assignment_map.get(candidate.candidate_id)
            if assignment is None:
                continue
            scored.append(
                self.score_one(
                    candidate=candidate,
                    bucket=assignment.bucket,
                    bucket_reason=assignment.bucket_reason,
                    signals=assignment.signals,
                    risk_flags=assignment.risk_flags,
                    all_candidates=candidates,
                    preferences=preferences,
                )
            )
        scored.sort(key=lambda x: x.scores.total_score, reverse=True)
        return ScoringResult(query_id=bucketing.query_id, items=scored)
