from __future__ import annotations

from dataclasses import dataclass, field

from rerank.bucket_assigner.models import (
    BUCKET_ALTERNATIVE,
    BUCKET_EXACT_MATCH,
    BUCKET_NEAR_MATCH,
    BUCKET_ORDER,
)
from rerank.config_defaults import DEFAULT_SUSPICIOUS_PRICE_RATIO
from rerank.constraint_processor.models import ConstraintAction, ConstraintResult
from rerank.rule_scorer.models import ScoredCandidate, ScoringResult

DEFAULT_BUCKET_QUOTA: dict[str, int] = {
    BUCKET_EXACT_MATCH: 9,
    BUCKET_NEAR_MATCH: 6,
    BUCKET_ALTERNATIVE: 6,
}


@dataclass
class ConstraintConfig:
    """V0 后处理约束：去重、曝光上限、分桶配额、top_k 裁剪。"""

    top_k: int = 30
    cap_window: int = 30
    max_per_platform: int = 3
    max_per_seller: int = 2
    bucket_quota: dict[str, int] = field(default_factory=lambda: dict(DEFAULT_BUCKET_QUOTA))

    exclude_buckets: tuple[str, ...] = ()

    # 硬过滤（与 scorer 解耦，仅做列表级剔除）
    enable_hard_risk_filter: bool = True
    min_seller_score: float = 3.0
    min_rating: float = 3.0
    min_rating_reviews: int = 50
    min_final_price: float = 0.01
    suspicious_price_ratio: float = DEFAULT_SUSPICIOUS_PRICE_RATIO

    query_min_price: float | None = None
    query_max_price: float | None = None
    platform_include: tuple[str, ...] = ()
    platform_exclude: tuple[str, ...] = ()
    seller_include: tuple[str, ...] = ()
    seller_exclude: tuple[str, ...] = ()
    required_stock_status: str | None = None
    require_self_operated: bool | None = None
    require_official_store: bool | None = None
    condition_include: tuple[str, ...] = ()
    condition_exclude: tuple[str, ...] = ()

    dedup_candidate_id: bool = True
    dedup_product_id: bool = True
    dedup_sku_id: bool = True
    dedup_spu_id: bool = True
    dedup_seller_product: bool = True
    dedup_platform_product: bool = True


class ConstraintProcessor:
    """Post-rank 列表约束：去重、曝光控制、分桶配额、top_k。

    不负责重新分桶、重新算核心分、拼装 response JSON。
    """

    def __init__(self, config: ConstraintConfig | None = None) -> None:
        self.config = config or ConstraintConfig()

    def _record(
        self,
        actions: list[ConstraintAction],
        candidate_id: str,
        action: str,
        reasons: list[str],
    ) -> None:
        actions.append(
            ConstraintAction(candidate_id=candidate_id, action=action, reasons=reasons)
        )

    def _hard_filter(self, items: list[ScoredCandidate]) -> tuple[list[ScoredCandidate], list[ScoredCandidate], list[ConstraintAction]]:
        cfg = self.config
        kept: list[ScoredCandidate] = []
        removed: list[ScoredCandidate] = []
        actions: list[ConstraintAction] = []

        for item in items:
            reasons: list[str] = []
            if item.bucket in cfg.exclude_buckets:
                reasons.append(f"bucket_excluded:{item.bucket}")

            if cfg.enable_hard_risk_filter:
                c = item.candidate
                if c.stock_status == "out_of_stock":
                    reasons.append("hard_filter:out_of_stock")
                if c.final_price < cfg.min_final_price:
                    reasons.append("hard_filter:invalid_price")
                if (
                    c.original_price > 0
                    and c.final_price > 0
                    and c.final_price < c.original_price * cfg.suspicious_price_ratio
                ):
                    reasons.append("hard_filter:suspicious_low_price")
                if c.seller_score is not None and c.seller_score < cfg.min_seller_score:
                    reasons.append("hard_filter:low_seller_score")
                if (
                    c.rating is not None
                    and c.review_count is not None
                    and c.review_count >= cfg.min_rating_reviews
                    and c.rating < cfg.min_rating
                ):
                    reasons.append("hard_filter:low_rating")

            reasons.extend(self._query_filter_reasons(item))

            if reasons:
                removed.append(item)
                self._record(actions, item.candidate_id, "removed", reasons)
            else:
                kept.append(item)

        return kept, removed, actions

    def _query_filter_reasons(self, item: ScoredCandidate) -> list[str]:
        cfg = self.config
        c = item.candidate
        reasons: list[str] = []

        if cfg.query_min_price is not None and c.final_price < cfg.query_min_price:
            reasons.append(f"query_filter:min_price:{cfg.query_min_price}")
        if cfg.query_max_price is not None and c.final_price > cfg.query_max_price:
            reasons.append(f"query_filter:max_price:{cfg.query_max_price}")

        platform = (c.platform or "").strip().lower()
        include_platforms = {x.strip().lower() for x in cfg.platform_include if x}
        exclude_platforms = {x.strip().lower() for x in cfg.platform_exclude if x}
        if include_platforms and platform not in include_platforms:
            reasons.append("query_filter:platform_not_included")
        if exclude_platforms and platform in exclude_platforms:
            reasons.append(f"query_filter:platform_excluded:{platform}")

        seller_id = (c.seller_id or "").strip()
        seller_name = (c.seller_name or "").strip()
        seller_keys = {seller_id, seller_name} - {""}
        include_sellers = {x.strip() for x in cfg.seller_include if x}
        exclude_sellers = {x.strip() for x in cfg.seller_exclude if x}
        if include_sellers and not (seller_keys & include_sellers):
            reasons.append("query_filter:seller_not_included")
        if exclude_sellers and (seller_keys & exclude_sellers):
            reasons.append("query_filter:seller_excluded")

        if cfg.required_stock_status and c.stock_status != cfg.required_stock_status:
            reasons.append(f"query_filter:stock_status:{cfg.required_stock_status}")
        if cfg.require_self_operated is not None and c.is_self_operated is not cfg.require_self_operated:
            reasons.append(f"query_filter:is_self_operated:{cfg.require_self_operated}")
        if cfg.require_official_store is not None and c.is_official_store is not cfg.require_official_store:
            reasons.append(f"query_filter:is_official_store:{cfg.require_official_store}")

        condition = str(
            c.attrs.get("condition_norm")
            or c.attrs.get("condition")
            or c.raw_attrs.get("condition_norm")
            or c.raw_attrs.get("condition")
            or ""
        ).strip().lower()
        include_conditions = {x.strip().lower() for x in cfg.condition_include if x}
        exclude_conditions = {x.strip().lower() for x in cfg.condition_exclude if x}
        if include_conditions and condition not in include_conditions:
            reasons.append("query_filter:condition_not_included")
        if exclude_conditions and condition in exclude_conditions:
            reasons.append(f"query_filter:condition_excluded:{condition}")

        return reasons

    def _dedup_keys(self, item: ScoredCandidate) -> list[tuple[str, str]]:
        cfg = self.config
        c = item.candidate
        keys: list[tuple[str, str]] = []

        if cfg.dedup_candidate_id:
            keys.append(("candidate_id", c.candidate_id))

        if cfg.dedup_sku_id and c.sku_id:
            keys.append(("sku_id", c.sku_id))
        if cfg.dedup_product_id and c.product_id:
            keys.append(("product_id", c.product_id))
        if cfg.dedup_spu_id and c.spu_id:
            keys.append(("spu_id", c.spu_id))

        if cfg.dedup_platform_product and c.product_id:
            platform = (c.platform or "unknown").strip().lower()
            keys.append(("platform_product", f"{platform}:{c.product_id}"))

        if cfg.dedup_seller_product and c.seller_id:
            product_key = c.product_id or c.spu_id or c.sku_id
            if product_key:
                keys.append(("seller_product", f"{c.seller_id}:{product_key}"))

        return keys

    def _dedup(
        self, items: list[ScoredCandidate]
    ) -> tuple[list[ScoredCandidate], list[ScoredCandidate], list[ConstraintAction]]:
        kept: list[ScoredCandidate] = []
        removed: list[ScoredCandidate] = []
        actions: list[ConstraintAction] = []
        key_owner: dict[tuple[str, str], str] = {}

        for item in items:
            keys = self._dedup_keys(item)
            conflict: tuple[str, str] | None = None
            owner_id: str | None = None
            for key in keys:
                owner = key_owner.get(key)
                if owner is not None and owner != item.candidate_id:
                    conflict = key
                    owner_id = owner
                    break

            if conflict is not None:
                removed.append(item)
                self._record(
                    actions,
                    item.candidate_id,
                    "deduped",
                    [f"duplicate_{conflict[0]}:{conflict[1]}", f"kept:{owner_id}"],
                )
                continue

            for key in keys:
                key_owner[key] = item.candidate_id
            kept.append(item)

        return kept, removed, actions

    def _platform_count(self, selected: list[ScoredCandidate], platform: str) -> int:
        target = platform.strip().lower()
        return sum(1 for x in selected if (x.candidate.platform or "").strip().lower() == target)

    def _seller_count(self, selected: list[ScoredCandidate], seller_id: str) -> int:
        return sum(1 for x in selected if x.candidate.seller_id == seller_id)

    def _exposure_ok(self, item: ScoredCandidate, selected: list[ScoredCandidate]) -> bool:
        cfg = self.config
        if len(selected) >= cfg.cap_window:
            return True

        c = item.candidate
        platform = (c.platform or "unknown").strip().lower()
        if self._platform_count(selected, platform) >= cfg.max_per_platform:
            return False

        if c.seller_id and self._seller_count(selected, c.seller_id) >= cfg.max_per_seller:
            return False

        return True

    def _pick_quota(
        self,
        pool: list[ScoredCandidate],
        selected: list[ScoredCandidate],
        used: set[str],
        bucket: str,
        quota: int,
        actions: list[ConstraintAction],
        phase: str,
    ) -> None:
        if quota <= 0:
            return

        effective_quota = min(quota, max(0, self.config.top_k - len(selected)))
        picked = 0
        for item in pool:
            if picked >= effective_quota:
                break
            if item.bucket != bucket:
                continue
            if item.candidate_id in used:
                continue
            if not self._exposure_ok(item, selected):
                continue

            selected.append(item)
            used.add(item.candidate_id)
            picked += 1
            self._record(
                actions,
                item.candidate_id,
                "selected",
                [phase, f"bucket:{bucket}", f"quota:{quota}"],
            )

    def _select_structured(
        self, pool: list[ScoredCandidate]
    ) -> tuple[list[ScoredCandidate], list[ScoredCandidate], list[ConstraintAction]]:
        cfg = self.config
        selected: list[ScoredCandidate] = []
        removed: list[ScoredCandidate] = []
        actions: list[ConstraintAction] = []
        used: set[str] = set()

        for bucket in BUCKET_ORDER:
            quota = cfg.bucket_quota.get(bucket, 0)
            self._pick_quota(
                pool,
                selected,
                used,
                bucket,
                quota,
                actions,
                phase="bucket_quota",
            )

        for item in pool:
            if len(selected) >= cfg.top_k:
                break
            if item.candidate_id in used:
                continue
            if not self._exposure_ok(item, selected):
                continue
            selected.append(item)
            used.add(item.candidate_id)
            self._record(actions, item.candidate_id, "selected", ["backfill_score"])

        for item in pool:
            if item.candidate_id in used:
                continue
            reason = "not_selected"
            if not self._exposure_ok(item, selected[: cfg.cap_window]):
                reason = "exposure_cap"
            removed.append(item)
            self._record(actions, item.candidate_id, "dropped", [reason])

        return selected, removed, actions

    def process(self, scoring: ScoringResult) -> ConstraintResult:
        rank_before = {
            item.candidate_id: rank for rank, item in enumerate(scoring.items, start=1)
        }

        pool = list(scoring.items)
        all_removed: list[ScoredCandidate] = []
        all_actions: list[ConstraintAction] = []

        pool, removed, actions = self._hard_filter(pool)
        all_removed.extend(removed)
        all_actions.extend(actions)

        pool, removed, actions = self._dedup(pool)
        all_removed.extend(removed)
        all_actions.extend(actions)

        kept, removed, actions = self._select_structured(pool)
        all_removed.extend(removed)
        all_actions.extend(actions)

        cfg = self.config
        if len(kept) > cfg.top_k:
            overflow = kept[cfg.top_k :]
            kept = kept[: cfg.top_k]
            for item in overflow:
                all_removed.append(item)
                self._record(
                    all_actions,
                    item.candidate_id,
                    "truncated",
                    [f"top_k:{cfg.top_k}"],
                )

        return ConstraintResult(
            query_id=scoring.query_id,
            kept=kept,
            removed=all_removed,
            actions=all_actions,
            rank_before=rank_before,
        )
