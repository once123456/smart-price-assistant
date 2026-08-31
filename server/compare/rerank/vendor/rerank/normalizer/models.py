from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class NormalizedQuery:
    """标准化后的查询，供分桶/打分匹配。"""

    query_id: str | None = None
    ocr_text: str | None = None
    ocr_text_clean: str | None = None
    query_category: str | None = None
    barcode: str | None = None
    brand: str | None = None
    model: str | None = None
    model_norm: str | None = None
    internal_category_id: str = "cat_unknown"
    internal_category: str = "未分类"
    platform_category: str | None = None
    attrs: dict[str, Any] = field(default_factory=dict)
    raw_attrs: dict[str, Any] = field(default_factory=dict)
    image_embedding: list[float] = field(default_factory=list)
    normalization_notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class NormalizedCandidate:
    """标准化后的候选；attrs 为 match-ready 归一字段，raw_attrs 保留原始值。"""

    candidate_id: str
    title: str
    title_clean: str = ""
    canonical_title: str | None = None
    product_id: str | None = None
    sku_id: str | None = None
    spu_id: str | None = None
    brand: str | None = None
    model: str | None = None
    attrs: dict[str, Any] = field(default_factory=dict)
    raw_attrs: dict[str, Any] = field(default_factory=dict)
    internal_category_id: str = "cat_unknown"
    internal_category: str = "未分类"
    platform_category: str | None = None
    recall_score: float | None = None
    recall_source: str | None = None
    image_similarity: float | None = None
    main_image_url: str | None = None
    product_url: str | None = None
    offer_id: str | None = None
    platform: str = "unknown"
    original_price: float = 0.0
    coupon_price: float | None = None
    shipping_fee: float = 0.0
    final_price: float = 0.0
    currency: str = "CNY"
    stock_status: str = "unknown"
    price_updated_at: str | None = None
    rating: float | None = None
    review_count: int | None = None
    sales: int | None = None
    seller_id: str | None = None
    seller_name: str | None = None
    seller_score: float | None = None
    is_self_operated: bool | None = None
    is_official_store: bool | None = None
    normalization_notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class NormalizationResult:
    query_id: str | None
    query: NormalizedQuery
    candidates: list[NormalizedCandidate]

    def to_dict(self) -> dict[str, Any]:
        return {
            "query_id": self.query_id,
            "query": self.query.to_dict(),
            "candidates": [c.to_dict() for c in self.candidates],
        }
