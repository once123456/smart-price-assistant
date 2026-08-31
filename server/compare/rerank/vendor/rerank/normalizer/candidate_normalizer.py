from __future__ import annotations

from pathlib import Path
from typing import Any

from rerank.normalizer.aliases import AliasRegistry
from rerank.normalizer.models import NormalizationResult, NormalizedCandidate, NormalizedQuery
from rerank.normalizer.normalizer_core import (
    AttributeNormalizer,
    TaxonomyRegistry,
    extract_barcode,
    first_non_empty,
)
from rerank.normalizer.text_utils import clean_text

# --- 平台 / 库存 / 价格字段别名（仅 candidate 侧）---

PLATFORM_ALIASES: dict[str, str] = {
    "jd": "jd", "jingdong": "jd", "京东": "jd",
    "tmall": "tmall", "taobao": "tmall", "天猫": "tmall", "淘宝": "tmall",
    "pdd": "pdd", "pinduoduo": "pdd", "拼多多": "pdd",
    "douyin": "douyin", "tiktok": "douyin", "抖音": "douyin",
}

STOCK_ALIASES: dict[str, set[str]] = {
    "in_stock": {"in_stock", "instock", "有货", "现货", "in stock", "available", "1"},
    "out_of_stock": {"out_of_stock", "outofstock", "无货", "缺货", "sold out", "0"},
    "pre_sale": {"pre_sale", "presale", "预售", "pre-sale"},
    "limited": {"limited", "限购", "少量"},
}

_PRICE_KEYS = {
    "original": ("original_price", "price", "list_price", "market_price", "标价", "原价"),
    "coupon": ("coupon_price", "deal_price", "activity_price", "promo_price", "券后价", "到手价"),
    "shipping": ("shipping_fee", "shipping", "freight", "postage", "运费", "邮费"),
    "updated_at": ("price_updated_at", "updated_at", "update_time", "price_update_time", "last_update"),
}
_SELLER_ID_KEYS = ("seller_id", "shop_id", "store_id", "vendor_id")
_SELLER_NAME_KEYS = ("seller_name", "shop_name", "store_name", "vendor_name", "seller")


def _to_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _to_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _lookup(raw: dict[str, Any], keys: tuple[str, ...], *containers: str) -> Any:
    for key in keys:
        val = raw.get(key)
        if val not in (None, "") and not isinstance(val, (dict, list)):
            return val
    for container in containers:
        block = raw.get(container)
        if isinstance(block, dict):
            for key in keys:
                val = block.get(key)
                if val not in (None, "") and not isinstance(val, (dict, list)):
                    return val
    return None


def _normalize_platform(value: Any) -> str:
    if value is None:
        return "unknown"
    key = str(value).strip()
    return PLATFORM_ALIASES.get(key.lower(), PLATFORM_ALIASES.get(key, key.lower()))


def _normalize_stock(value: Any) -> str:
    if value is None:
        return "unknown"
    text = str(value).strip().lower()
    for canonical, aliases in STOCK_ALIASES.items():
        if text in aliases:
            return canonical
    return "unknown"


def _pick_primary_offer(raw: dict[str, Any]) -> dict[str, Any] | None:
    offers = raw.get("offers")
    if not isinstance(offers, list) or not offers:
        return None
    valid = [o for o in offers if isinstance(o, dict)]
    if not valid:
        return None

    def payable(offer: dict[str, Any]) -> float:
        if offer.get("final_price") is not None:
            return _to_float(offer["final_price"], default=float("inf"))
        coupon = _to_float(offer.get("coupon_price"), default=-1.0)
        price = _to_float(offer.get("price"))
        shipping = _to_float(offer.get("shipping_fee"))
        return (coupon if coupon >= 0 else price) + shipping

    in_stock = [o for o in valid if _normalize_stock(o.get("stock_status")) == "in_stock"]
    return min(in_stock or valid, key=payable)


def _merge_primary_offer(raw: dict[str, Any]) -> dict[str, Any]:
    offer = _pick_primary_offer(raw)
    if not offer:
        return raw
    merged = dict(raw)
    merged["_primary_offer"] = offer
    price_block = dict(merged.get("price") or {})
    for key in (
        "platform",
        "price",
        "coupon_price",
        "shipping_fee",
        "stock_status",
        "price_updated_at",
        "final_price",
        "currency",
        "offer_id",
        "url",
    ):
        if key not in price_block and offer.get(key) is not None:
            price_block[key] = offer[key]
    merged["price"] = price_block
    seller_block = dict(merged.get("seller") or {})
    for key in ("seller_id", "seller_name"):
        if key not in seller_block and offer.get(key) is not None:
            seller_block[key] = offer[key]
    merged["seller"] = seller_block
    return merged


def _normalize_price(raw: dict[str, Any], notes: list[str]) -> dict[str, Any]:
    original_price = _to_float(_lookup(raw, _PRICE_KEYS["original"], "price"))
    coupon_price = _to_float(_lookup(raw, _PRICE_KEYS["coupon"], "price"), default=-1.0)
    shipping_fee = _to_float(_lookup(raw, _PRICE_KEYS["shipping"], "price"))

    if coupon_price < 0:
        coupon_val: float | None = None
        payable = original_price
        notes.append("coupon_price missing, final_price uses original_price")
    else:
        coupon_val = coupon_price
        payable = coupon_price

    final_price = round(payable + shipping_fee, 2)
    notes.append(f"final_price={final_price} (payable={payable}, shipping={shipping_fee})")
    return {
        "original_price": round(original_price, 2),
        "coupon_price": round(coupon_val, 2) if coupon_val is not None else None,
        "shipping_fee": round(shipping_fee, 2),
        "final_price": final_price,
        "currency": str(_lookup(raw, ("currency",), "price") or "CNY"),
        "offer_id": (
            str(_lookup(raw, ("offer_id",), "price"))
            if _lookup(raw, ("offer_id",), "price") is not None
            else None
        ),
    }


def _normalize_platform_fields(raw: dict[str, Any], notes: list[str]) -> dict[str, Any]:
    platform_raw = _lookup(raw, ("platform", "channel", "site", "平台"), "price") or raw.get("channel")
    stock_raw = _lookup(raw, ("stock_status", "stock", "inventory_status", "库存"), "price")
    updated_at = _lookup(raw, _PRICE_KEYS["updated_at"], "price")
    seller_id = _lookup(raw, _SELLER_ID_KEYS, "seller")
    seller_name = _lookup(raw, _SELLER_NAME_KEYS, "seller")
    if seller_id or seller_name:
        notes.append("seller fields unified")
    return {
        "platform": _normalize_platform(platform_raw),
        "stock_status": _normalize_stock(stock_raw),
        "price_updated_at": str(updated_at) if updated_at is not None else None,
        "seller_id": str(seller_id) if seller_id is not None else None,
        "seller_name": str(seller_name) if seller_name is not None else None,
    }


def _shared_deps(
    taxonomy_path: Path | str | None,
    aliases_path: Path | str | None,
) -> tuple[TaxonomyRegistry, AttributeNormalizer]:
    aliases = AliasRegistry(aliases_path)
    return TaxonomyRegistry(taxonomy_path), AttributeNormalizer(aliases)


class QueryNormalizer:
    def __init__(
        self,
        taxonomy: TaxonomyRegistry | None = None,
        attr_normalizer: AttributeNormalizer | None = None,
    ) -> None:
        self.taxonomy = taxonomy or TaxonomyRegistry()
        self.attr_normalizer = attr_normalizer or AttributeNormalizer()

    def normalize_one(self, raw: dict[str, Any]) -> NormalizedQuery:
        notes: list[str] = []
        structured = raw.get("structured_attrs") if isinstance(raw.get("structured_attrs"), dict) else {}

        ocr_raw = raw.get("ocr_text") or raw.get("raw_text")
        ocr_clean = clean_text(ocr_raw) if ocr_raw else None
        if ocr_raw and ocr_clean != ocr_raw:
            notes.append("ocr_text cleaned")

        brand, model, attrs, raw_attrs = self.attr_normalizer.complete_and_canonicalize(
            title=ocr_clean or "",
            ocr_text=ocr_clean,
            brand=structured.get("brand"),
            model=structured.get("model"),
            attrs=structured,
            notes=notes,
        )

        barcode = extract_barcode(structured) or extract_barcode(raw)
        if barcode:
            attrs["gtin"] = barcode
            notes.append(f"barcode unified: {barcode}")

        if structured.get("category_norm"):
            attrs["category_norm"] = clean_text(str(structured["category_norm"]))
        for key in ("internal_category_id", "internal_category"):
            if structured.get(key):
                attrs[key] = structured[key]

        platform_category = first_non_empty(raw.get("query_category"), structured.get("category"))
        platform_category_str = clean_text(str(platform_category)) if platform_category else None
        category_id = attrs.get("internal_category_id")
        category_name = attrs.get("internal_category")

        if not category_id or not category_name:
            category_id, category_name, platform_category_str = self.taxonomy.resolve_category(
                platform="unknown",
                category=platform_category_str,
                title=ocr_clean or "",
                notes=notes,
            )
            attrs["internal_category_id"] = category_id
            attrs["internal_category"] = category_name

        embedding = raw.get("query_image_embedding")
        return NormalizedQuery(
            query_id=raw.get("query_id"),
            ocr_text=ocr_raw if isinstance(ocr_raw, str) else None,
            ocr_text_clean=ocr_clean,
            query_category=platform_category_str,
            barcode=barcode or raw.get("barcode"),
            brand=brand,
            model=model,
            model_norm=attrs.get("model_norm"),
            internal_category_id=category_id,
            internal_category=category_name,
            platform_category=platform_category_str,
            attrs=attrs,
            raw_attrs=raw_attrs,
            image_embedding=embedding if isinstance(embedding, list) else [],
            normalization_notes=notes,
        )


class CandidateNormalizer:
    def __init__(
        self,
        taxonomy: TaxonomyRegistry | None = None,
        attr_normalizer: AttributeNormalizer | None = None,
        taxonomy_path: Path | str | None = None,
        aliases_path: Path | str | None = None,
    ) -> None:
        if taxonomy is None or attr_normalizer is None:
            taxonomy, attr_normalizer = _shared_deps(taxonomy_path, aliases_path)
        self.taxonomy = taxonomy
        self.attr_normalizer = attr_normalizer

    @staticmethod
    def normalize_platform(platform: Any) -> str:
        return _normalize_platform(platform)

    @staticmethod
    def normalize_stock_status(status: Any) -> str:
        return _normalize_stock(status)

    def normalize_one(self, raw: dict[str, Any]) -> NormalizedCandidate:
        notes: list[str] = []
        raw = _merge_primary_offer(raw)
        title_raw = str(first_non_empty(raw.get("title"), raw.get("name"), raw.get("product_name"), ""))
        title_clean = clean_text(title_raw)

        attrs_in = raw.get("attrs") or raw.get("attributes") or {}
        if not isinstance(attrs_in, dict):
            attrs_in = {}

        brand, model, attrs, raw_attrs = self.attr_normalizer.complete_and_canonicalize(
            title=title_clean,
            ocr_text=None,
            brand=raw.get("brand"),
            model=raw.get("model"),
            attrs=attrs_in,
            notes=notes,
        )
        if gtin := extract_barcode(attrs) or extract_barcode(raw):
            attrs["gtin"] = gtin

        platform_fields = _normalize_platform_fields(raw, notes)
        price_fields = _normalize_price(raw, notes)
        category_id, category_name, platform_category = self.taxonomy.resolve_category(
            platform=platform_fields["platform"],
            category=raw.get("category"),
            title=title_clean,
            notes=notes,
        )
        quality = raw.get("quality") if isinstance(raw.get("quality"), dict) else {}

        return NormalizedCandidate(
            candidate_id=str(raw.get("candidate_id") or raw.get("id") or ""),
            title=title_raw,
            title_clean=title_clean,
            canonical_title=first_non_empty(raw.get("canonical_title")),
            product_id=first_non_empty(raw.get("product_id"), raw.get("item_id")),
            sku_id=first_non_empty(raw.get("sku_id"), raw.get("sku")),
            spu_id=first_non_empty(raw.get("spu_id"), raw.get("spu")),
            brand=brand,
            model=model,
            attrs=attrs,
            raw_attrs=raw_attrs,
            internal_category_id=category_id,
            internal_category=category_name,
            platform_category=platform_category,
            recall_score=_to_float(raw["recall_score"]) if raw.get("recall_score") is not None else None,
            recall_source=first_non_empty(raw.get("recall_source"), raw.get("recall_channel")),
            image_similarity=_to_float(raw["image_similarity"]) if raw.get("image_similarity") is not None else None,
            main_image_url=first_non_empty(raw.get("main_image_url"), raw.get("image_url")),
            product_url=first_non_empty(
                raw.get("product_url"),
                raw.get("url"),
                _lookup(raw, ("url",), "price"),
            ),
            offer_id=price_fields["offer_id"],
            platform=platform_fields["platform"],
            original_price=price_fields["original_price"],
            coupon_price=price_fields["coupon_price"],
            shipping_fee=price_fields["shipping_fee"],
            final_price=price_fields["final_price"],
            currency=price_fields["currency"],
            stock_status=platform_fields["stock_status"],
            price_updated_at=platform_fields["price_updated_at"],
            rating=_to_float(quality["rating"]) if quality.get("rating") is not None else (
                _to_float(raw["rating"]) if raw.get("rating") is not None else None
            ),
            review_count=_to_int(quality.get("review_count") or raw.get("review_count")),
            sales=_to_int(quality.get("sales") or raw.get("sales")),
            seller_id=platform_fields["seller_id"],
            seller_name=platform_fields["seller_name"],
            seller_score=_to_float(quality["seller_score"]) if quality.get("seller_score") is not None else None,
            is_self_operated=quality.get("is_self_operated") if "is_self_operated" in quality else raw.get("is_self_operated"),
            is_official_store=quality.get("is_official_store") if "is_official_store" in quality else raw.get("is_official_store"),
            normalization_notes=notes,
        )

    def normalize_many(self, candidates: list[dict[str, Any]]) -> list[NormalizedCandidate]:
        return [self.normalize_one(item) for item in candidates]


class RequestNormalizer:
    def __init__(
        self,
        taxonomy_path: Path | str | None = None,
        aliases_path: Path | str | None = None,
    ) -> None:
        taxonomy, attr_normalizer = _shared_deps(taxonomy_path, aliases_path)
        self.query_normalizer = QueryNormalizer(taxonomy, attr_normalizer)
        self.candidate_normalizer = CandidateNormalizer(taxonomy, attr_normalizer)

    def normalize(self, request: dict[str, Any]) -> NormalizationResult:
        query = self.query_normalizer.normalize_one(request.get("query") or {})
        candidates = self.candidate_normalizer.normalize_many(
            request.get("candidates") or request.get("items") or []
        )
        return NormalizationResult(query_id=query.query_id, query=query, candidates=candidates)


def normalize_request(
    request: dict[str, Any],
    taxonomy_path: Path | str | None = None,
) -> NormalizationResult:
    return RequestNormalizer(taxonomy_path=taxonomy_path).normalize(request)
