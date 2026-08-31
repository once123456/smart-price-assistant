from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, ConfigDict


# =========================
# Enums
# =========================

class StockStatus(str, Enum):
    IN_STOCK = "in_stock"
    OUT_OF_STOCK = "out_of_stock"
    PREORDER = "preorder"
    UNKNOWN = "unknown"


class RecallSource(str, Enum):
    VECTOR_RECALL = "vector_recall"
    TEXT_RECALL = "text_recall"
    OCR_RECALL = "ocr_recall"
    BARCODE_RECALL = "barcode_recall"
    MULTI_CHANNEL = "multi_channel"
    UNKNOWN = "unknown"


class MatchType(str, Enum):
    EXACT_MATCH = "exact_match"
    NEAR_MATCH = "near_match"
    ALTERNATIVE = "alternative"
    UNKNOWN = "unknown"


class WarningLevel(str, Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class ResponseStatus(str, Enum):
    SUCCESS = "success"
    PARTIAL_SUCCESS = "partial_success"
    FAILED = "failed"


# =========================
# Base shared models
# =========================

class QueryStructuredAttrs(BaseModel):
    model_config = ConfigDict(extra="allow")

    brand: Optional[str] = None
    model: Optional[str] = None
    model_norm: Optional[str] = None
    spec: Optional[str] = None
    storage: Optional[str] = None
    color: Optional[str] = None
    color_norm: Optional[str] = None
    category: Optional[str] = None
    category_norm: Optional[str] = None
    gtin: Optional[str] = None
    mpn: Optional[str] = None
    condition: Optional[str] = None


class QueryFilters(BaseModel):
    platform_include: List[str] = Field(default_factory=list)
    platform_exclude: List[str] = Field(default_factory=list)
    seller_include: List[str] = Field(default_factory=list)
    seller_exclude: List[str] = Field(default_factory=list)
    stock_status: Optional[StockStatus] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    is_self_operated: Optional[bool] = None
    is_official_store: Optional[bool] = None
    condition_include: List[str] = Field(default_factory=list)
    condition_exclude: List[str] = Field(default_factory=list)


class QueryPreferences(BaseModel):
    prefer_low_price: Optional[bool] = None
    prefer_official_store: Optional[bool] = None
    prefer_self_operated: Optional[bool] = None
    prefer_high_rating: Optional[bool] = None


class QueryNlCarryover(BaseModel):
    """Previous-turn NL state; pass back on the next rerank to refine filters/preferences."""

    nl_turn: int = 0
    last_raw_text: Optional[str] = None
    combined_raw_text: Optional[str] = None
    structured_attrs: QueryStructuredAttrs = Field(default_factory=QueryStructuredAttrs)
    filters: QueryFilters = Field(default_factory=QueryFilters)
    preferences: QueryPreferences = Field(default_factory=QueryPreferences)


class CandidateAttrs(BaseModel):
    model_config = ConfigDict(extra="allow")

    storage: Optional[str] = None
    storage_norm: Optional[str] = None
    color: Optional[str] = None
    color_norm: Optional[str] = None
    network: Optional[str] = None
    condition: Optional[str] = None
    condition_norm: Optional[str] = None
    version: Optional[str] = None
    bundle_type: Optional[str] = None
    warranty: Optional[str] = None
    is_refurbished: Optional[bool] = None


class QueryObject(BaseModel):
    query_id: str
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    query_time: Optional[datetime] = None
    raw_text: Optional[str] = None
    barcode: Optional[str] = None
    query_image_embedding: List[float] = Field(default_factory=list)
    ocr_text: Optional[str] = None
    structured_attrs: QueryStructuredAttrs
    filters: QueryFilters = Field(default_factory=QueryFilters)
    preferences: QueryPreferences = Field(default_factory=QueryPreferences)
    query_category: Optional[str] = None
    nl_carryover: Optional[QueryNlCarryover] = None


class Offer(BaseModel):
    offer_id: str
    platform: str
    seller_id: Optional[str] = None
    seller_name: Optional[str] = None

    price: float
    coupon_price: Optional[float] = None
    shipping_fee: float = 0.0
    final_price: Optional[float] = None
    currency: str = "CNY"

    stock_status: StockStatus = StockStatus.UNKNOWN
    item_condition: Optional[str] = None
    url: Optional[str] = None
    price_updated_at: Optional[datetime] = None


class QualitySignals(BaseModel):
    rating: Optional[float] = None
    review_count: Optional[int] = None
    sales: Optional[int] = None
    seller_score: Optional[float] = None
    is_self_operated: Optional[bool] = None
    is_official_store: Optional[bool] = None
    return_policy_score: Optional[float] = None


class CandidateProduct(BaseModel):
    candidate_id: str
    product_id: str
    sku_id: Optional[str] = None
    spu_id: Optional[str] = None

    title: str
    canonical_title: Optional[str] = None
    brand: Optional[str] = None
    category: Optional[str] = None
    gtin: Optional[str] = None
    mpn: Optional[str] = None

    main_image_url: Optional[str] = None
    product_url: Optional[str] = None

    attrs: CandidateAttrs = Field(default_factory=CandidateAttrs)

    image_similarity: Optional[float] = None
    recall_score: Optional[float] = None
    recall_source: RecallSource = RecallSource.UNKNOWN

    offers: List[Offer] = Field(default_factory=list)
    quality: Optional[QualitySignals] = None


class RerankContext(BaseModel):
    region: Optional[str] = None
    device: Optional[str] = None
    app_version: Optional[str] = None


class RerankControls(BaseModel):
    top_k: int = 20
    enable_dedup: bool = True
    enable_risk_filter: bool = True
    enable_alternative_block: bool = True
    debug: bool = True


# =========================
# Request model
# =========================

class RerankRequest(BaseModel):
    request_id: str
    query: QueryObject
    candidates: List[CandidateProduct] = Field(default_factory=list)
    context: Optional[RerankContext] = None
    controls: RerankControls = Field(default_factory=RerankControls)


# =========================
# Response shared models
# =========================

class QueryConfidence(BaseModel):
    brand: Optional[float] = None
    model: Optional[float] = None
    spec: Optional[float] = None
    color: Optional[float] = None


class QueryUnderstanding(BaseModel):
    category: Optional[str] = None
    brand: Optional[str] = None
    model: Optional[str] = None
    spec: Optional[str] = None
    color: Optional[str] = None
    barcode: Optional[str] = None
    confidence: Optional[QueryConfidence] = None
    raw_text: Optional[str] = None
    parser: Optional[str] = None
    parse_reasons: List[str] = Field(default_factory=list)
    applied_filters: QueryFilters = Field(default_factory=QueryFilters)
    applied_preferences: QueryPreferences = Field(default_factory=QueryPreferences)
    nl_turn: int = 0
    combined_raw_text: Optional[str] = None
    nl_carryover: Optional[QueryNlCarryover] = None
    cleared_fields: List[str] = Field(default_factory=list)


class MetaInfo(BaseModel):
    request_id: str
    query_id: str
    status: ResponseStatus = ResponseStatus.SUCCESS
    message: Optional[str] = None
    rerank_version: str = "v0.2.2"
    latency_ms: Optional[int] = None
    candidate_count_in: Optional[int] = None
    candidate_count_out: Optional[int] = None
    generated_at: Optional[datetime] = None


class ResponseSummary(BaseModel):
    best_match_candidate_id: Optional[str] = None
    best_match_confidence: Optional[float] = None
    best_match_type: MatchType = MatchType.UNKNOWN

    lowest_final_price: Optional[float] = None
    lowest_price_platform: Optional[str] = None

    offer_count: int = 0
    warning_count: int = 0
    has_exact_match: bool = False


class BestOfferCard(BaseModel):
    platform: str
    seller_name: Optional[str] = None
    final_price: float
    stock_status: StockStatus = StockStatus.UNKNOWN
    price_updated_at: Optional[datetime] = None


class ExactMatchCluster(BaseModel):
    candidate_id: str
    product_id: str
    sku_id: Optional[str] = None
    spu_id: Optional[str] = None

    title: str
    brand: Optional[str] = None
    category: Optional[str] = None
    attrs: Dict[str, Any] = Field(default_factory=dict)

    main_image_url: Optional[str] = None

    match_type: MatchType = MatchType.EXACT_MATCH
    match_confidence: Optional[float] = None
    match_reasons: List[str] = Field(default_factory=list)

    best_offer: Optional[BestOfferCard] = None


class OfferCard(BaseModel):
    offer_id: str
    candidate_id: str

    platform: str
    seller_id: Optional[str] = None
    seller_name: Optional[str] = None

    is_self_operated: Optional[bool] = None
    is_official_store: Optional[bool] = None

    price: float
    coupon_price: Optional[float] = None
    shipping_fee: float = 0.0
    final_price: float
    currency: str = "CNY"

    stock_status: StockStatus = StockStatus.UNKNOWN
    url: Optional[str] = None
    price_updated_at: Optional[datetime] = None

    quality_score: Optional[float] = None
    price_rank: Optional[int] = None


class SimilarProductCard(BaseModel):
    candidate_id: str
    title: str
    main_image_url: Optional[str] = None

    match_type: MatchType = MatchType.NEAR_MATCH
    match_confidence: Optional[float] = None
    difference_summary: List[str] = Field(default_factory=list)

    best_offer: Optional[BestOfferCard] = None


class AlternativeProductCard(BaseModel):
    candidate_id: str
    title: str
    main_image_url: Optional[str] = None
    reason_tags: List[str] = Field(default_factory=list)
    best_offer: Optional[BestOfferCard] = None


class WarningItem(BaseModel):
    code: str
    level: WarningLevel = WarningLevel.INFO
    message: str


class ResponseBlocks(BaseModel):
    exact_match_cluster: Optional[ExactMatchCluster] = None
    price_compare_offers: List[OfferCard] = Field(default_factory=list)
    similar_products: List[SimilarProductCard] = Field(default_factory=list)
    alternatives: List[AlternativeProductCard] = Field(default_factory=list)
    warnings: List[WarningItem] = Field(default_factory=list)


# =========================
# Debug models
# =========================

class ScoreBreakdown(BaseModel):
    bucket_bias: float = 0.0
    match_score: float = 0.0
    price_score: float = 0.0
    quality_score: float = 0.0
    source_score: float = 0.0
    preference_bonus: float = 0.0
    risk_penalty: float = 0.0
    final_score: float = 0.0


class CandidateTrace(BaseModel):
    candidate_id: str
    bucket: str
    bucket_reason: List[str] = Field(default_factory=list)
    score_breakdown: ScoreBreakdown = Field(default_factory=ScoreBreakdown)
    risk_flags: List[str] = Field(default_factory=list)
    filtered: bool = False
    filter_reasons: List[str] = Field(default_factory=list)
    rank_before_constraints: Optional[int] = None
    rank_after_constraints: Optional[int] = None


class BucketStats(BaseModel):
    exact_match: int = 0
    near_match: int = 0
    alternative: int = 0
    filtered_out: int = 0


class DebugInfo(BaseModel):
    bucket_stats: BucketStats = Field(default_factory=BucketStats)
    candidate_traces: List[CandidateTrace] = Field(default_factory=list)
    parsed_query: Optional[Dict[str, Any]] = None


# =========================
# Response model
# =========================

class RerankResponse(BaseModel):
    meta: MetaInfo
    query_understanding: QueryUnderstanding
    summary: ResponseSummary
    blocks: ResponseBlocks
    debug_info: Optional[DebugInfo] = None