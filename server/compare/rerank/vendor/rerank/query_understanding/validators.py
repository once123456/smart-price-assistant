from __future__ import annotations

from typing import Any

from rerank.query_understanding.filter_parser import PLATFORM_ALIASES
from rerank.query_understanding.models import (
    ParsedQueryFilters,
    ParsedQueryPreferences,
    ParsedQueryUnderstanding,
)

ALLOWED_STRUCTURED_ATTRS = {
    "brand",
    "model",
    "storage",
    "color",
    "category",
    "condition",
    "spec",
}
ALLOWED_STOCK_STATUS = {"in_stock", "out_of_stock", "preorder", "unknown"}
ALLOWED_CLEAR_PATHS = {
    "filters.min_price",
    "filters.max_price",
    "filters.platform_include",
    "filters.platform_exclude",
    "filters.seller_include",
    "filters.seller_exclude",
    "filters.stock_status",
    "filters.is_self_operated",
    "filters.is_official_store",
    "preferences.prefer_low_price",
    "preferences.prefer_official_store",
    "preferences.prefer_self_operated",
    "preferences.prefer_high_rating",
}
CONDITION_ALIASES = {
    "全新": "new",
    "new": "new",
    "二手": "used",
    "used": "used",
    "官方翻新": "refurbished",
    "refurbished": "refurbished",
}


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _clean_bool(value: Any) -> bool | None:
    return value if isinstance(value, bool) else None


def _clean_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number >= 0 else None


def _clean_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for item in value:
        text = _clean_str(item)
        if text and text not in result:
            result.append(text)
    return result


def _normalize_platforms(value: Any) -> list[str]:
    platforms: list[str] = []
    for item in _clean_list(value):
        key = item.strip()
        canonical = PLATFORM_ALIASES.get(key.lower(), PLATFORM_ALIASES.get(key, key.lower()))
        if canonical in {"jd", "tmall", "pdd", "douyin"} and canonical not in platforms:
            platforms.append(canonical)
    return platforms


def _normalize_conditions(value: Any) -> list[str]:
    conditions: list[str] = []
    for item in _clean_list(value):
        canonical = CONDITION_ALIASES.get(item.lower(), CONDITION_ALIASES.get(item, item.lower()))
        if canonical in {"new", "used", "refurbished"} and canonical not in conditions:
            conditions.append(canonical)
    return conditions


def _clean_confidence(value: Any) -> float | None:
    number = _clean_float(value)
    if number is None:
        return None
    return min(1.0, max(0.0, number))


def parsed_from_llm_payload(raw_text: str, payload: dict[str, Any]) -> ParsedQueryUnderstanding:
    attrs_raw = _as_dict(payload.get("structured_attrs"))
    filters_raw = _as_dict(payload.get("filters"))
    prefs_raw = _as_dict(payload.get("preferences"))

    attrs: dict[str, Any] = {}
    for key in ALLOWED_STRUCTURED_ATTRS:
        value = _clean_str(attrs_raw.get(key))
        if value is not None:
            attrs[key] = value

    stock_status = _clean_str(filters_raw.get("stock_status"))
    if stock_status not in ALLOWED_STOCK_STATUS:
        stock_status = None

    filters = ParsedQueryFilters(
        platform_include=_normalize_platforms(filters_raw.get("platform_include")),
        platform_exclude=_normalize_platforms(filters_raw.get("platform_exclude")),
        seller_include=_clean_list(filters_raw.get("seller_include")),
        seller_exclude=_clean_list(filters_raw.get("seller_exclude")),
        stock_status=stock_status,
        min_price=_clean_float(filters_raw.get("min_price")),
        max_price=_clean_float(filters_raw.get("max_price")),
        is_self_operated=_clean_bool(filters_raw.get("is_self_operated")),
        is_official_store=_clean_bool(filters_raw.get("is_official_store")),
        condition_include=_normalize_conditions(filters_raw.get("condition_include")),
        condition_exclude=_normalize_conditions(filters_raw.get("condition_exclude")),
    )

    preferences = ParsedQueryPreferences(
        prefer_low_price=_clean_bool(prefs_raw.get("prefer_low_price")),
        prefer_official_store=_clean_bool(prefs_raw.get("prefer_official_store")),
        prefer_self_operated=_clean_bool(prefs_raw.get("prefer_self_operated")),
        prefer_high_rating=_clean_bool(prefs_raw.get("prefer_high_rating")),
    )

    cleared_fields = [
        path
        for path in _clean_list(payload.get("cleared_fields"))
        if path in ALLOWED_CLEAR_PATHS
    ]

    return ParsedQueryUnderstanding(
        raw_text=raw_text,
        structured_attrs=attrs,
        filters=filters,
        preferences=preferences,
        reasons=_clean_list(payload.get("reasons")),
        cleared_fields=cleared_fields,
        confidence=_clean_confidence(payload.get("confidence")),
        parser="llm",
    )
