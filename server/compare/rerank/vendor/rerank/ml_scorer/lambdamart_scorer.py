from __future__ import annotations

from pathlib import Path
from typing import Any

from rerank.bucket_assigner.models import BucketingResult
from rerank.ltr_dataset import FeatureSpec, encode_feature_row, load_feature_spec
from rerank.ml_scorer.feature_builder import feature_row_from_scored_candidate
from rerank.ml_scorer.models import LambdaMARTConfig
from rerank.normalizer.models import NormalizedCandidate
from rerank.rule_scorer import RuleScorer
from rerank.rule_scorer.models import ScoringResult


class LambdaMARTScorer:
    """LightGBM LambdaMART scorer with RuleScorer breakdown features."""

    def __init__(
        self,
        booster: Any,
        feature_spec: FeatureSpec,
        *,
        base_scorer: RuleScorer | None = None,
    ) -> None:
        self.booster = booster
        self.feature_spec = feature_spec
        self.base_scorer = base_scorer or RuleScorer()

    @classmethod
    def from_files(
        cls,
        model_path: str | Path,
        feature_map_path: str | Path,
        *,
        base_scorer: RuleScorer | None = None,
    ) -> "LambdaMARTScorer":
        try:
            import lightgbm as lgb
        except ImportError as exc:
            raise RuntimeError(
                "lightgbm is required to load LambdaMARTScorer. Install with: pip install lightgbm"
            ) from exc
        booster = lgb.Booster(model_file=str(model_path))
        return cls(
            booster=booster,
            feature_spec=load_feature_spec(feature_map_path),
            base_scorer=base_scorer,
        )

    @classmethod
    def from_config(cls, config: LambdaMARTConfig) -> "LambdaMARTScorer":
        return cls.from_files(config.model_path, config.feature_map_path)

    def score(
        self,
        candidates: list[NormalizedCandidate],
        bucketing: BucketingResult,
        *,
        preferences: dict[str, Any] | None = None,
    ) -> ScoringResult:
        base_result = self.base_scorer.score(
            candidates,
            bucketing,
            preferences=preferences,
        )
        assignment_map = bucketing.assignment_map()
        rows = [
            feature_row_from_scored_candidate(
                item,
                assignment_map.get(item.candidate_id),
            )
            for item in base_result.items
        ]
        x = [encode_feature_row(row, self.feature_spec) for row in rows]
        preds = self.booster.predict(x) if x else []
        for item, pred in zip(base_result.items, preds):
            item.scores.total_score = float(pred)
        base_result.items.sort(key=lambda item: item.scores.total_score, reverse=True)
        return base_result
