from __future__ import annotations

import time
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Callable

from rerank.bucket_assigner import BucketAssigner
from rerank.bucket_assigner.models import BucketingResult
from rerank.constraint_processor import ConstraintConfig, ConstraintProcessor
from rerank.constraint_processor.models import ConstraintResult
from rerank.normalizer import normalize_request
from rerank.normalizer.models import NormalizationResult
from rerank.query_understanding import QueryFilterParser
from rerank.query_understanding.merge import (
    apply_carryover_to_query,
    apply_parsed_turn,
    build_parsed_meta,
    merge_missing,
    normalize_carryover,
    restore_explicit_fields,
    snapshot_explicit_fields,
)
from rerank.query_understanding.protocol import QueryUnderstandingParser
from rerank.result_composer import ComposedResponse, ResultComposer
from rerank.rule_scorer import RuleScorer
from rerank.rule_scorer.models import ScoringResult
from schemas.schemas import RerankRequest


NormalizerFn = Callable[[dict[str, Any]], NormalizationResult]


@dataclass
class RerankServiceRun:
    request: dict[str, Any]
    normalized: NormalizationResult
    bucketing: BucketingResult
    scoring: ScoringResult
    constrained: ConstraintResult
    latency_ms: int
    debug: bool
    include_alternatives: bool


@dataclass
class RerankServiceConfig:
    """服务层配置：只控制编排行为，不承载排序规则。"""

    raise_on_error: bool = False
    default_debug: bool = False


@dataclass
class RerankService:
    """V0 重排服务总控层。

    职责：
    - 编排 normalizer -> bucket_assigner -> rule_scorer -> constraint_processor -> result_composer
    - 统计耗时
    - 做简单异常处理
    - 支持依赖注入，便于测试和替换 scorer / constraint 等子模块

    不负责：
    - 直接写分桶、打分、约束规则
    - 直接拼 response 字段
    - 绑定 FastAPI 路由对象
    """

    normalizer: NormalizerFn = normalize_request
    bucket_assigner: BucketAssigner = field(default_factory=BucketAssigner)
    rule_scorer: RuleScorer = field(default_factory=RuleScorer)
    constraint_processor: ConstraintProcessor = field(default_factory=ConstraintProcessor)
    result_composer: ResultComposer = field(default_factory=ResultComposer)
    query_filter_parser: QueryUnderstandingParser = field(default_factory=QueryFilterParser)
    config: RerankServiceConfig = field(default_factory=RerankServiceConfig)

    @staticmethod
    def _request_to_dict(request: dict[str, Any] | RerankRequest) -> dict[str, Any]:
        if isinstance(request, RerankRequest):
            return request.model_dump(mode="json", exclude_none=False)
        return request

    def _debug_enabled(self, request: dict[str, Any]) -> bool:
        controls = request.get("controls") if isinstance(request.get("controls"), dict) else {}
        if "debug" in controls:
            return bool(controls["debug"])
        return self.config.default_debug

    @staticmethod
    def _controls(request: dict[str, Any]) -> dict[str, Any]:
        controls = request.get("controls")
        return controls if isinstance(controls, dict) else {}

    @staticmethod
    def _query_filters(request: dict[str, Any]) -> dict[str, Any]:
        query = request.get("query") if isinstance(request.get("query"), dict) else {}
        filters = query.get("filters")
        return filters if isinstance(filters, dict) else {}

    @staticmethod
    def _query_preferences(request: dict[str, Any]) -> dict[str, Any]:
        query = request.get("query") if isinstance(request.get("query"), dict) else {}
        preferences = query.get("preferences")
        return preferences if isinstance(preferences, dict) else {}

    @staticmethod
    def _merge_missing(target: dict[str, Any], source: dict[str, Any]) -> None:
        merge_missing(target, source)

    def _prepare_request(self, request: dict[str, Any]) -> dict[str, Any]:
        prepared = deepcopy(request)
        query = prepared.get("query") if isinstance(prepared.get("query"), dict) else {}
        explicit_snap = snapshot_explicit_fields(query)
        carryover_dict = normalize_carryover(query.get("nl_carryover"))
        prior_nl_turn = 0
        had_carryover = False

        if carryover_dict:
            had_carryover = True
            prior_nl_turn = apply_carryover_to_query(query, carryover_dict)

        raw_text = query.get("raw_text") or query.get("ocr_text")
        current = str(raw_text).strip() if raw_text else ""
        parsed = None

        if current:
            parsed = self.query_filter_parser.parse(current, nl_carryover=carryover_dict)
            apply_parsed_turn(
                query,
                parsed,
                override=had_carryover or prior_nl_turn > 0,
            )

        restore_explicit_fields(query, explicit_snap)

        if not current and not had_carryover:
            prepared["query"] = query
            return prepared

        query["_parsed_query_understanding"] = build_parsed_meta(
            query,
            parsed=parsed,
            prior_nl_turn=prior_nl_turn,
            had_carryover=had_carryover,
        )
        prepared["query"] = query
        return prepared

    def _constraint_config_from_controls(self, request: dict[str, Any]) -> ConstraintConfig:
        """Build per-request constraint config without mutating injected dependencies."""

        controls = self._controls(request)
        base = self.constraint_processor.config
        cfg = ConstraintConfig(
            top_k=base.top_k,
            cap_window=base.cap_window,
            max_per_platform=base.max_per_platform,
            max_per_seller=base.max_per_seller,
            bucket_quota=dict(base.bucket_quota),
            exclude_buckets=base.exclude_buckets,
            enable_hard_risk_filter=base.enable_hard_risk_filter,
            min_seller_score=base.min_seller_score,
            min_rating=base.min_rating,
            min_rating_reviews=base.min_rating_reviews,
            min_final_price=base.min_final_price,
            suspicious_price_ratio=base.suspicious_price_ratio,
            dedup_candidate_id=base.dedup_candidate_id,
            dedup_product_id=base.dedup_product_id,
            dedup_sku_id=base.dedup_sku_id,
            dedup_spu_id=base.dedup_spu_id,
            dedup_seller_product=base.dedup_seller_product,
            dedup_platform_product=base.dedup_platform_product,
            query_min_price=base.query_min_price,
            query_max_price=base.query_max_price,
            platform_include=base.platform_include,
            platform_exclude=base.platform_exclude,
            seller_include=base.seller_include,
            seller_exclude=base.seller_exclude,
            required_stock_status=base.required_stock_status,
            require_self_operated=base.require_self_operated,
            require_official_store=base.require_official_store,
            condition_include=base.condition_include,
            condition_exclude=base.condition_exclude,
        )

        if controls.get("top_k") is not None:
            cfg.top_k = max(0, int(controls["top_k"]))
        if controls.get("enable_risk_filter") is not None:
            cfg.enable_hard_risk_filter = bool(controls["enable_risk_filter"])
        if controls.get("enable_dedup") is not None and not bool(controls["enable_dedup"]):
            cfg.dedup_candidate_id = False
            cfg.dedup_product_id = False
            cfg.dedup_sku_id = False
            cfg.dedup_spu_id = False
            cfg.dedup_seller_product = False
            cfg.dedup_platform_product = False
        if controls.get("dedup_spu_id") is not None:
            cfg.dedup_spu_id = bool(controls["dedup_spu_id"])
        if controls.get("max_per_platform") is not None:
            cfg.max_per_platform = max(0, int(controls["max_per_platform"]))

        filters = self._query_filters(request)
        if filters.get("min_price") is not None:
            cfg.query_min_price = float(filters["min_price"])
        if filters.get("max_price") is not None:
            cfg.query_max_price = float(filters["max_price"])
        if filters.get("platform_include"):
            cfg.platform_include = tuple(str(x) for x in filters["platform_include"])
        if filters.get("platform_exclude"):
            cfg.platform_exclude = tuple(str(x) for x in filters["platform_exclude"])
        if filters.get("seller_include"):
            cfg.seller_include = tuple(str(x) for x in filters["seller_include"])
        if filters.get("seller_exclude"):
            cfg.seller_exclude = tuple(str(x) for x in filters["seller_exclude"])
        if filters.get("stock_status"):
            cfg.required_stock_status = str(filters["stock_status"])
        if filters.get("is_self_operated") is not None:
            cfg.require_self_operated = bool(filters["is_self_operated"])
        if filters.get("is_official_store") is not None:
            cfg.require_official_store = bool(filters["is_official_store"])
        if filters.get("condition_include"):
            cfg.condition_include = tuple(str(x) for x in filters["condition_include"])
        if filters.get("condition_exclude"):
            cfg.condition_exclude = tuple(str(x) for x in filters["condition_exclude"])
        return cfg

    def _alternative_block_enabled(self, request: dict[str, Any]) -> bool:
        controls = self._controls(request)
        if controls.get("enable_alternative_block") is None:
            return True
        return bool(controls["enable_alternative_block"])

    def run_stages(self, request: dict[str, Any] | RerankRequest) -> RerankServiceRun:
        started = time.perf_counter()
        request_dict = self._prepare_request(self._request_to_dict(request))
        debug = self._debug_enabled(request_dict)

        normalized = self.normalizer(request_dict)
        bucketing = self.bucket_assigner.assign_normalized(
            normalized.query,
            normalized.candidates,
        )
        scoring = self.rule_scorer.score(
            normalized.candidates,
            bucketing,
            preferences=self._query_preferences(request_dict),
        )
        constraint_processor = ConstraintProcessor(
            self._constraint_config_from_controls(request_dict)
        )
        constrained = constraint_processor.process(scoring)
        latency_ms = int((time.perf_counter() - started) * 1000)

        return RerankServiceRun(
            request=request_dict,
            normalized=normalized,
            bucketing=bucketing,
            scoring=scoring,
            constrained=constrained,
            latency_ms=latency_ms,
            debug=debug,
            include_alternatives=self._alternative_block_enabled(request_dict),
        )

    def rerank(self, request: dict[str, Any] | RerankRequest) -> ComposedResponse:
        started = time.perf_counter()
        request_dict = self._request_to_dict(request)
        debug = self._debug_enabled(request_dict)

        try:
            run = self.run_stages(request_dict)

            return self.result_composer.compose(
                request=run.request,
                normalized=run.normalized,
                scoring=run.scoring,
                constraint=run.constrained,
                debug=run.debug,
                latency_ms=run.latency_ms,
                include_alternatives=run.include_alternatives,
            )
        except Exception as exc:
            if self.config.raise_on_error:
                raise
            latency_ms = int((time.perf_counter() - started) * 1000)
            return self.result_composer.compose_error(
                request_dict,
                error=exc,
                latency_ms=latency_ms,
                debug=debug,
            )

    def rerank_dict(self, request: dict[str, Any] | RerankRequest) -> dict[str, Any]:
        return self.rerank(request).to_dict()


def rerank(request: dict[str, Any] | RerankRequest) -> ComposedResponse:
    return RerankService().rerank(request)


def rerank_dict(request: dict[str, Any] | RerankRequest) -> dict[str, Any]:
    return RerankService().rerank_dict(request)
