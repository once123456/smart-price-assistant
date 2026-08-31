from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from rerank.bucket_assigner.models import (
    BUCKET_ALTERNATIVE,
    BUCKET_EXACT_MATCH,
    BUCKET_FILTERED_OUT,
    BUCKET_NEAR_MATCH,
)
from rerank.constraint_processor.models import ConstraintResult
from rerank.normalizer.models import NormalizationResult, NormalizedQuery
from rerank.result_composer.models import RERANK_VERSION, ComposedResponse
from rerank.rule_scorer.models import ScoredCandidate, ScoringResult
from schemas.schemas import (
    AlternativeProductCard,
    BestOfferCard,
    BucketStats,
    CandidateTrace,
    DebugInfo,
    ExactMatchCluster,
    MatchType,
    MetaInfo,
    OfferCard,
    QueryConfidence,
    QueryFilters,
    QueryNlCarryover,
    QueryPreferences,
    QueryStructuredAttrs,
    QueryUnderstanding,
    ResponseBlocks,
    ResponseStatus,
    ResponseSummary,
    RerankResponse,
    ScoreBreakdown,
    SimilarProductCard,
    StockStatus,
    WarningItem,
    WarningLevel,
)

RISK_TO_DIFFERENCE: dict[str, str] = {
    "risk_color_mismatch": "color_mismatch",
    "risk_storage_conflict": "storage_mismatch",
    "risk_spec_conflict": "spec_mismatch",
    "risk_model_conflict": "model_mismatch",
    "risk_brand_conflict": "brand_mismatch",
    "risk_condition_mismatch": "condition_mismatch",
    "risk_version_mismatch": "version_mismatch",
    "risk_category_conflict": "category_mismatch",
}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _to_stock_status(value: str | None) -> StockStatus:
    if not value:
        return StockStatus.UNKNOWN
    text = value.strip().lower()
    mapping = {
        "in_stock": StockStatus.IN_STOCK,
        "out_of_stock": StockStatus.OUT_OF_STOCK,
        "pre_sale": StockStatus.PREORDER,
        "preorder": StockStatus.PREORDER,
    }
    return mapping.get(text, StockStatus.UNKNOWN)


def _bucket_to_match_type(bucket: str) -> MatchType:
    if bucket == BUCKET_EXACT_MATCH:
        return MatchType.EXACT_MATCH
    if bucket == BUCKET_NEAR_MATCH:
        return MatchType.NEAR_MATCH
    if bucket == BUCKET_ALTERNATIVE:
        return MatchType.ALTERNATIVE
    return MatchType.UNKNOWN


def _match_confidence(item: ScoredCandidate) -> float:
    # V0：将规则总分映射到 0~1，便于前端展示
    return round(min(1.0, max(0.0, item.scores.total_score / 125.0)), 4)


def _quality_score_norm(item: ScoredCandidate) -> float:
    return round(min(1.0, max(0.0, item.scores.quality_score / 12.0)), 4)


def _parse_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    text = str(value).strip()
    if not text:
        return None
    try:
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        return datetime.fromisoformat(text)
    except ValueError:
        return None


class ResultComposer:
    """纯组装层：将流水线中间结果转为稳定的 RerankResponse（Pydantic 校验）。

    不负责分桶、打分、改排名。
    """

    def __init__(self, rerank_version: str = RERANK_VERSION) -> None:
        self.rerank_version = rerank_version

    @staticmethod
    def _raw_candidate_index(request: dict[str, Any]) -> dict[str, dict[str, Any]]:
        index: dict[str, dict[str, Any]] = {}
        for raw in request.get("candidates") or []:
            if not isinstance(raw, dict):
                continue
            cid = raw.get("candidate_id") or raw.get("id")
            if cid:
                index[str(cid)] = raw
        return index

    @staticmethod
    def _lookup_raw(raw_index: dict[str, dict[str, Any]], candidate_id: str, *keys: str) -> Any:
        raw = raw_index.get(candidate_id) or {}
        for key in keys:
            val = raw.get(key)
            if val not in (None, ""):
                return val
        return None

    def _build_meta(
        self,
        request: dict[str, Any],
        normalized: NormalizationResult,
        constraint: ConstraintResult,
        *,
        latency_ms: int | None,
        status: ResponseStatus,
        message: str | None,
    ) -> MetaInfo:
        query_id = normalized.query_id or normalized.query.query_id or ""
        return MetaInfo(
            request_id=str(request.get("request_id") or ""),
            query_id=str(query_id),
            status=status,
            message=message,
            rerank_version=self.rerank_version,
            latency_ms=latency_ms,
            candidate_count_in=len(normalized.candidates),
            candidate_count_out=len(constraint.kept),
            generated_at=_utc_now(),
        )

    @staticmethod
    def _applied_filters_from_request(req_query: dict[str, Any]) -> QueryFilters:
        raw = req_query.get("filters")
        if isinstance(raw, dict):
            return QueryFilters.model_validate(raw)
        return QueryFilters()

    @staticmethod
    def _applied_preferences_from_request(req_query: dict[str, Any]) -> QueryPreferences:
        raw = req_query.get("preferences")
        if isinstance(raw, dict):
            return QueryPreferences.model_validate(raw)
        return QueryPreferences()

    @staticmethod
    def _parsed_query_meta(req_query: dict[str, Any]) -> tuple[str | None, str | None, list[str]]:
        parsed_query = req_query.get("_parsed_query_understanding")
        parsed_dict = parsed_query if isinstance(parsed_query, dict) else {}
        parse_reasons = parsed_dict.get("reasons")
        if not isinstance(parse_reasons, list):
            parse_reasons = []
        raw_text = req_query.get("raw_text") or req_query.get("ocr_text")
        parser = parsed_dict.get("parser") if parsed_dict else None
        return (
            str(raw_text) if raw_text else None,
            str(parser) if parser else None,
            [str(x) for x in parse_reasons],
        )

    @staticmethod
    def _cleared_fields_from_request(req_query: dict[str, Any]) -> list[str]:
        parsed_query = req_query.get("_parsed_query_understanding")
        parsed_dict = parsed_query if isinstance(parsed_query, dict) else {}
        cleared = parsed_dict.get("cleared_fields")
        if not isinstance(cleared, list):
            return []
        return [str(x) for x in cleared]

    @staticmethod
    def _nl_session_fields(
        req_query: dict[str, Any],
        *,
        applied_filters: QueryFilters,
        applied_preferences: QueryPreferences,
        structured: dict[str, Any],
    ) -> tuple[int, str | None, QueryNlCarryover]:
        parsed_query = req_query.get("_parsed_query_understanding")
        parsed_dict = parsed_query if isinstance(parsed_query, dict) else {}
        nl_turn = int(parsed_dict.get("nl_turn") or 0)
        combined_raw = parsed_dict.get("combined_raw_text")
        combined_text = str(combined_raw) if combined_raw else None
        last_raw = req_query.get("raw_text") or req_query.get("ocr_text")

        carryover = QueryNlCarryover(
            nl_turn=nl_turn,
            last_raw_text=str(last_raw) if last_raw else None,
            combined_raw_text=combined_text,
            structured_attrs=QueryStructuredAttrs.model_validate(structured or {}),
            filters=applied_filters,
            preferences=applied_preferences,
        )
        return nl_turn, combined_text, carryover

    def _query_understanding_from_request(
        self,
        raw_query: dict[str, Any],
        structured: dict[str, Any],
    ) -> QueryUnderstanding:
        raw_text, parser, parse_reasons = self._parsed_query_meta(raw_query)
        applied_filters = self._applied_filters_from_request(raw_query)
        applied_preferences = self._applied_preferences_from_request(raw_query)
        nl_turn, combined_raw_text, nl_carryover = self._nl_session_fields(
            raw_query,
            applied_filters=applied_filters,
            applied_preferences=applied_preferences,
            structured=structured,
        )
        return QueryUnderstanding(
            category=raw_query.get("query_category") or structured.get("category"),
            brand=structured.get("brand"),
            model=structured.get("model"),
            spec=structured.get("spec") or structured.get("storage"),
            color=structured.get("color"),
            barcode=raw_query.get("barcode"),
            confidence=QueryConfidence(),
            raw_text=raw_text,
            parser=parser,
            parse_reasons=parse_reasons,
            applied_filters=applied_filters,
            applied_preferences=applied_preferences,
            nl_turn=nl_turn,
            combined_raw_text=combined_raw_text,
            nl_carryover=nl_carryover,
            cleared_fields=self._cleared_fields_from_request(raw_query),
        )

    def _build_query_understanding(self, query: NormalizedQuery, request: dict[str, Any]) -> QueryUnderstanding:
        req_query = request.get("query") if isinstance(request.get("query"), dict) else {}
        attrs = query.attrs or {}
        structured = req_query.get("structured_attrs") if isinstance(req_query.get("structured_attrs"), dict) else {}
        raw_text, parser, parse_reasons = self._parsed_query_meta(req_query)

        def _conf(present: bool, strong: bool = False) -> float:
            if not present:
                return 0.35
            return 0.96 if strong else 0.88

        confidence = QueryConfidence(
            brand=_conf(bool(query.brand), True),
            model=_conf(bool(query.model), True),
            spec=_conf(bool(attrs.get("storage") or attrs.get("spec") or structured.get("spec"))),
            color=_conf(bool(attrs.get("color") or structured.get("color"))),
        )

        applied_filters = self._applied_filters_from_request(req_query)
        applied_preferences = self._applied_preferences_from_request(req_query)
        nl_turn, combined_raw_text, nl_carryover = self._nl_session_fields(
            req_query,
            applied_filters=applied_filters,
            applied_preferences=applied_preferences,
            structured=structured,
        )

        return QueryUnderstanding(
            category=query.query_category or query.internal_category or structured.get("category"),
            brand=query.brand,
            model=query.model,
            spec=attrs.get("spec") or attrs.get("storage") or structured.get("spec"),
            color=attrs.get("color") or structured.get("color"),
            barcode=query.barcode,
            confidence=confidence,
            raw_text=raw_text,
            parser=parser,
            parse_reasons=parse_reasons,
            applied_filters=applied_filters,
            applied_preferences=applied_preferences,
            nl_turn=nl_turn,
            combined_raw_text=combined_raw_text,
            nl_carryover=nl_carryover,
            cleared_fields=self._cleared_fields_from_request(req_query),
        )

    def _best_offer_card(
        self,
        item: ScoredCandidate,
    ) -> BestOfferCard:
        c = item.candidate
        return BestOfferCard(
            platform=c.platform or "unknown",
            seller_name=c.seller_name,
            final_price=c.final_price,
            stock_status=_to_stock_status(c.stock_status),
            price_updated_at=_parse_datetime(c.price_updated_at),
        )

    def _display_attrs(self, item: ScoredCandidate) -> dict[str, Any]:
        attrs = dict(item.candidate.attrs or {})
        raw = item.candidate.raw_attrs or {}
        for key in ("storage", "color", "condition", "spec"):
            if key not in attrs and raw.get(key):
                attrs[key] = raw[key]
        return attrs

    def _difference_summary(self, item: ScoredCandidate) -> list[str]:
        tags: list[str] = []
        for flag in item.risk_flags:
            mapped = RISK_TO_DIFFERENCE.get(flag)
            if mapped and mapped not in tags:
                tags.append(mapped)
        if not tags:
            for reason in item.bucket_reason:
                if "color" in reason and "conflict" in reason:
                    tags.append("color_mismatch")
                elif "storage" in reason and "conflict" in reason:
                    tags.append("storage_mismatch")
        return tags

    def _build_exact_cluster(
        self,
        exact_items: list[ScoredCandidate],
        raw_index: dict[str, dict[str, Any]],
    ) -> ExactMatchCluster | None:
        if not exact_items:
            return None
        item = exact_items[0]
        c = item.candidate
        return ExactMatchCluster(
            candidate_id=c.candidate_id,
            product_id=c.product_id or c.candidate_id,
            sku_id=c.sku_id,
            spu_id=c.spu_id,
            title=c.title,
            brand=c.brand,
            category=c.internal_category or c.platform_category,
            attrs=self._display_attrs(item),
            main_image_url=c.main_image_url
            or self._lookup_raw(raw_index, c.candidate_id, "main_image_url"),
            match_type=MatchType.EXACT_MATCH,
            match_confidence=_match_confidence(item),
            match_reasons=list(item.bucket_reason),
            best_offer=self._best_offer_card(item),
        )

    def _build_offer_cards(
        self,
        items: list[ScoredCandidate],
        raw_index: dict[str, dict[str, Any]],
    ) -> list[OfferCard]:
        priced = [x for x in items if x.candidate.final_price > 0]
        priced.sort(key=lambda x: x.candidate.final_price)
        cards: list[OfferCard] = []
        for rank, item in enumerate(priced, start=1):
            c = item.candidate
            raw = raw_index.get(c.candidate_id) or {}
            quality = raw.get("quality") if isinstance(raw.get("quality"), dict) else {}
            cards.append(
                OfferCard(
                    offer_id=c.offer_id or f"offer_{c.candidate_id}",
                    candidate_id=c.candidate_id,
                    platform=c.platform or "unknown",
                    seller_id=c.seller_id,
                    seller_name=c.seller_name,
                    is_self_operated=c.is_self_operated,
                    is_official_store=c.is_official_store
                    if c.is_official_store is not None
                    else quality.get("is_official_store"),
                    price=c.original_price or c.final_price,
                    coupon_price=c.coupon_price,
                    shipping_fee=c.shipping_fee,
                    final_price=c.final_price,
                    currency=c.currency or "CNY",
                    stock_status=_to_stock_status(c.stock_status),
                    url=c.product_url
                    or self._lookup_raw(raw_index, c.candidate_id, "product_url", "url"),
                    price_updated_at=_parse_datetime(c.price_updated_at),
                    quality_score=_quality_score_norm(item),
                    price_rank=rank,
                )
            )
        return cards

    def _build_similar_products(
        self,
        near_items: list[ScoredCandidate],
        raw_index: dict[str, dict[str, Any]],
    ) -> list[SimilarProductCard]:
        cards: list[SimilarProductCard] = []
        for item in near_items:
            c = item.candidate
            cards.append(
                SimilarProductCard(
                    candidate_id=c.candidate_id,
                    title=c.title,
                    main_image_url=c.main_image_url
                    or self._lookup_raw(raw_index, c.candidate_id, "main_image_url"),
                    match_type=MatchType.NEAR_MATCH,
                    match_confidence=_match_confidence(item),
                    difference_summary=self._difference_summary(item),
                    best_offer=self._best_offer_card(item),
                )
            )
        return cards

    def _build_alternatives(
        self,
        alt_items: list[ScoredCandidate],
        raw_index: dict[str, dict[str, Any]],
    ) -> list[AlternativeProductCard]:
        cards: list[AlternativeProductCard] = []
        for item in alt_items:
            c = item.candidate
            tags = list(item.bucket_reason[:3]) or self._difference_summary(item) or ["alternative_recall"]
            cards.append(
                AlternativeProductCard(
                    candidate_id=c.candidate_id,
                    title=c.title,
                    main_image_url=c.main_image_url
                    or self._lookup_raw(raw_index, c.candidate_id, "main_image_url"),
                    reason_tags=tags,
                    best_offer=self._best_offer_card(item),
                )
            )
        return cards

    def _build_warnings(
        self,
        kept: list[ScoredCandidate],
        scoring: ScoringResult,
        constraint: ConstraintResult,
    ) -> list[WarningItem]:
        warnings: list[WarningItem] = []
        has_exact = any(x.bucket == BUCKET_EXACT_MATCH for x in kept)
        if kept and not has_exact:
            warnings.append(
                WarningItem(
                    code="NO_EXACT_MATCH",
                    level=WarningLevel.WARNING,
                    message="未找到完全同款，已展示近似或替代商品。",
                )
            )

        near_color = [
            x
            for x in kept
            if x.bucket == BUCKET_NEAR_MATCH and "risk_color_mismatch" in x.risk_flags
        ]
        if near_color:
            warnings.append(
                WarningItem(
                    code="COLOR_MISMATCH_IN_CANDIDATES",
                    level=WarningLevel.INFO,
                    message="部分候选商品颜色与查询不一致，已降权处理。",
                )
            )

        if len(constraint.removed) > 0:
            warnings.append(
                WarningItem(
                    code="CANDIDATES_FILTERED",
                    level=WarningLevel.INFO,
                    message=f"有 {len(constraint.removed)} 个候选因去重或风险规则未进入最终结果。",
                )
            )

        if not kept and scoring.items:
            warnings.append(
                WarningItem(
                    code="EMPTY_RESULT",
                    level=WarningLevel.ERROR,
                    message="所有候选均未通过约束，结果为空。",
                )
            )

        return warnings

    def _build_summary(
        self,
        kept: list[ScoredCandidate],
        offer_cards: list[OfferCard],
        warnings: list[WarningItem],
    ) -> ResponseSummary:
        best = kept[0] if kept else None
        lowest = offer_cards[0] if offer_cards else None
        return ResponseSummary(
            best_match_candidate_id=best.candidate_id if best else None,
            best_match_confidence=_match_confidence(best) if best else None,
            best_match_type=_bucket_to_match_type(best.bucket) if best else MatchType.UNKNOWN,
            lowest_final_price=lowest.final_price if lowest else None,
            lowest_price_platform=lowest.platform if lowest else None,
            offer_count=len(offer_cards),
            warning_count=len(warnings),
            has_exact_match=any(x.bucket == BUCKET_EXACT_MATCH for x in kept),
        )

    def _score_breakdown_view(self, item: ScoredCandidate) -> ScoreBreakdown:
        s = item.scores
        return ScoreBreakdown(
            bucket_bias=s.bucket_bias,
            match_score=s.match_score,
            price_score=s.price_score,
            quality_score=s.quality_score,
            source_score=s.source_score,
            preference_bonus=s.preference_bonus,
            risk_penalty=s.risk_penalty,
            final_score=s.total_score,
        )

    def _build_debug_info(
        self,
        request: dict[str, Any],
        scoring: ScoringResult,
        constraint: ConstraintResult,
    ) -> DebugInfo:
        removed_ids = {x.candidate_id for x in constraint.removed}
        action_reasons: dict[str, list[str]] = {}
        for action in constraint.actions:
            action_reasons.setdefault(action.candidate_id, []).extend(action.reasons)
        stats = BucketStats()
        traces: list[CandidateTrace] = []

        for item in scoring.items:
            bucket = item.bucket
            if bucket == BUCKET_EXACT_MATCH:
                stats.exact_match += 1
            elif bucket == BUCKET_NEAR_MATCH:
                stats.near_match += 1
            elif bucket == BUCKET_ALTERNATIVE:
                stats.alternative += 1
            elif bucket == BUCKET_FILTERED_OUT:
                stats.filtered_out += 1

            traces.append(
                CandidateTrace(
                    candidate_id=item.candidate_id,
                    bucket=bucket,
                    bucket_reason=list(item.bucket_reason),
                    score_breakdown=self._score_breakdown_view(item),
                    risk_flags=list(item.risk_flags),
                    filtered=item.candidate_id in removed_ids,
                    filter_reasons=action_reasons.get(item.candidate_id, []),
                    rank_before_constraints=constraint.rank_before.get(item.candidate_id),
                    rank_after_constraints=next(
                        (rank for rank, kept in enumerate(constraint.kept, start=1) if kept.candidate_id == item.candidate_id),
                        None,
                    ),
                )
            )

        query = request.get("query") if isinstance(request.get("query"), dict) else {}
        parsed_query = query.get("_parsed_query_understanding")
        return DebugInfo(
            bucket_stats=stats,
            candidate_traces=traces,
            parsed_query=parsed_query if isinstance(parsed_query, dict) else None,
        )

    def compose(
        self,
        request: dict[str, Any],
        normalized: NormalizationResult,
        scoring: ScoringResult,
        constraint: ConstraintResult,
        *,
        debug: bool | None = None,
        latency_ms: int | None = None,
        include_alternatives: bool = True,
    ) -> ComposedResponse:
        controls = request.get("controls") if isinstance(request.get("controls"), dict) else {}
        debug_mode = debug if debug is not None else bool(controls.get("debug", False))

        kept = list(constraint.kept)
        raw_index = self._raw_candidate_index(request)

        exact_items = [x for x in kept if x.bucket == BUCKET_EXACT_MATCH]
        near_items = [x for x in kept if x.bucket == BUCKET_NEAR_MATCH]
        alt_items = [x for x in kept if x.bucket == BUCKET_ALTERNATIVE]

        offer_cards = self._build_offer_cards(exact_items, raw_index)
        warnings = self._build_warnings(kept, scoring, constraint)

        status = ResponseStatus.SUCCESS
        message: str | None = None
        if not kept:
            status = ResponseStatus.PARTIAL_SUCCESS if scoring.items else ResponseStatus.FAILED
            message = "no_candidates_after_constraints"

        blocks = ResponseBlocks(
            exact_match_cluster=self._build_exact_cluster(exact_items, raw_index),
            price_compare_offers=offer_cards,
            similar_products=self._build_similar_products(near_items, raw_index),
            alternatives=self._build_alternatives(alt_items, raw_index)
            if include_alternatives
            else [],
            warnings=warnings,
        )

        body = RerankResponse(
            meta=self._build_meta(
                request,
                normalized,
                constraint,
                latency_ms=latency_ms,
                status=status,
                message=message,
            ),
            query_understanding=self._build_query_understanding(normalized.query, request),
            summary=self._build_summary(kept, offer_cards, warnings),
            blocks=blocks,
            debug_info=self._build_debug_info(request, scoring, constraint) if debug_mode else None,
        )

        return ComposedResponse(body=body)

    def compose_error(
        self,
        request: dict[str, Any] | None,
        *,
        error: Exception,
        latency_ms: int | None = None,
        debug: bool = False,
    ) -> ComposedResponse:
        """组装服务层异常响应；业务 service 只负责捕获并委托这里生成协议。"""

        request = request or {}
        raw_query = request.get("query") if isinstance(request.get("query"), dict) else {}
        structured = (
            raw_query.get("structured_attrs")
            if isinstance(raw_query.get("structured_attrs"), dict)
            else {}
        )

        warnings = [
            WarningItem(
                code="RERANK_SERVICE_ERROR",
                level=WarningLevel.ERROR,
                message="重排服务处理失败，已返回空结果。",
            )
        ]

        body = RerankResponse(
            meta=MetaInfo(
                request_id=str(request.get("request_id") or ""),
                query_id=str(raw_query.get("query_id") or ""),
                status=ResponseStatus.FAILED,
                message=str(error),
                rerank_version=self.rerank_version,
                latency_ms=latency_ms,
                candidate_count_in=len(request.get("candidates") or []),
                candidate_count_out=0,
                generated_at=_utc_now(),
            ),
            query_understanding=self._query_understanding_from_request(raw_query, structured),
            summary=ResponseSummary(warning_count=len(warnings)),
            blocks=ResponseBlocks(warnings=warnings),
            debug_info=DebugInfo() if debug else None,
        )
        return ComposedResponse(body=body)
