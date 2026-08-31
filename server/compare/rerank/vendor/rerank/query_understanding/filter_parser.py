from __future__ import annotations

import re
from typing import Any

from rerank.normalizer.aliases import AliasRegistry
from rerank.query_understanding.models import (
    ParsedQueryFilters,
    ParsedQueryPreferences,
    ParsedQueryUnderstanding,
)


PLATFORM_ALIASES: dict[str, str] = {
    "京东": "jd",
    "jd": "jd",
    "天猫": "tmall",
    "淘宝": "tmall",
    "tmall": "tmall",
    "拼多多": "pdd",
    "pdd": "pdd",
    "抖音": "douyin",
    "douyin": "douyin",
}


def _unique_append(values: list[str], value: str) -> None:
    if value and value not in values:
        values.append(value)


def _price_value(raw: str) -> float:
    value = float(raw)
    return value * 10000 if "万" in raw else value


class QueryFilterParser:
    """Rule-based parser for high-confidence natural-language filters."""

    def __init__(self, aliases: AliasRegistry | None = None) -> None:
        self.aliases = aliases or AliasRegistry()

    def parse(
        self,
        text: str | None,
        *,
        nl_carryover: dict[str, Any] | None = None,
    ) -> ParsedQueryUnderstanding:
        del nl_carryover  # rule parser does not use carryover context
        raw_text = (text or "").strip()
        parsed = ParsedQueryUnderstanding(raw_text=raw_text)
        if not raw_text:
            return parsed

        lowered = raw_text.lower()
        self._parse_price(raw_text, parsed.filters, parsed.reasons)
        self._parse_platform(lowered, raw_text, parsed.filters, parsed.reasons)
        self._parse_seller(raw_text, parsed.filters, parsed.reasons)
        self._parse_stock(raw_text, parsed.filters, parsed.reasons)
        self._parse_store(raw_text, parsed.filters, parsed.preferences, parsed.reasons)
        self._parse_condition(raw_text, parsed.filters, parsed.reasons)
        self._parse_preferences(raw_text, parsed.preferences, parsed.reasons)
        self._parse_attrs(lowered, raw_text, parsed.structured_attrs, parsed.reasons)
        self._parse_clears(raw_text, parsed.cleared_fields, parsed.reasons)
        return parsed

    def _parse_price(
        self,
        text: str,
        filters: ParsedQueryFilters,
        reasons: list[str],
    ) -> None:
        range_match = re.search(r"(\d+(?:\.\d+)?万?)\s*(?:到|至|-|~)\s*(\d+(?:\.\d+)?万?)", text)
        if range_match:
            filters.min_price = _price_value(range_match.group(1))
            filters.max_price = _price_value(range_match.group(2))
            reasons.append("price_range")
            if filters.min_price > filters.max_price:
                filters.min_price, filters.max_price = filters.max_price, filters.min_price
                reasons.append("price_range_swapped")
            return

        max_match = re.search(
            r"(\d+(?:\.\d+)?万?)\s*(?:以下|以内|内)|(?:低于|小于|不超过|不高于|最多|最高)\s*(\d+(?:\.\d+)?万?)",
            text,
        )
        if max_match:
            value = max_match.group(1) or max_match.group(2)
            filters.max_price = _price_value(value)
            reasons.append("max_price")

        min_match = re.search(
            r"(\d+(?:\.\d+)?万?)\s*(?:以上|起)|(?:高于|大于|不低于|至少|最低)\s*(\d+(?:\.\d+)?万?)",
            text,
        )
        if min_match:
            value = min_match.group(1) or min_match.group(2)
            filters.min_price = _price_value(value)
            reasons.append("min_price")

        if (
            filters.min_price is not None
            and filters.max_price is not None
            and filters.min_price > filters.max_price
        ):
            filters.min_price, filters.max_price = filters.max_price, filters.min_price
            reasons.append("price_range_swapped")

    def _parse_platform(
        self,
        lowered: str,
        original: str,
        filters: ParsedQueryFilters,
        reasons: list[str],
    ) -> None:
        intent: dict[str, str] = {}
        for alias, canonical in PLATFORM_ALIASES.items():
            haystack = lowered if alias.isascii() else original
            needle = alias.lower() if alias.isascii() else alias
            if needle not in haystack:
                continue
            if f"不要{alias}" in original or f"排除{alias}" in original:
                intent[canonical] = "exclude"
                reasons.append(f"platform_exclude:{canonical}")
            else:
                intent[canonical] = "include"
                reasons.append(f"platform_include:{canonical}")

        filters.platform_include = [p for p, mode in intent.items() if mode == "include"]
        filters.platform_exclude = [p for p, mode in intent.items() if mode == "exclude"]
        for plat in list(filters.platform_include):
            if plat in filters.platform_exclude:
                filters.platform_include.remove(plat)
                reasons.append(f"platform_resolved:{plat}")

    def _parse_seller(
        self,
        text: str,
        filters: ParsedQueryFilters,
        reasons: list[str],
    ) -> None:
        for match in re.finditer(r"(?:店铺|卖家)[:：]\s*([^\s,，;；]+)", text):
            name = match.group(1).strip()
            if name:
                _unique_append(filters.seller_include, name)
                reasons.append(f"seller_include:{name}")

        for match in re.finditer(r"[「\"']([^」\"']+)[」\"']", text):
            name = match.group(1).strip()
            if name and ("店" in name or "旗舰" in name):
                _unique_append(filters.seller_include, name)
                reasons.append(f"seller_include:{name}")

        exclude_match = re.search(r"排除\s*([^\s,，;；]+店)", text)
        if exclude_match:
            name = exclude_match.group(1).strip()
            _unique_append(filters.seller_exclude, name)
            reasons.append(f"seller_exclude:{name}")

    def _parse_clears(
        self,
        text: str,
        cleared_fields: list[str],
        reasons: list[str],
    ) -> None:
        clear_rules: list[tuple[tuple[str, ...], list[str]]] = [
            (("不限价格", "取消价格", "去掉价格", "价格不限", "不要价格限制"), ["filters.min_price", "filters.max_price"]),
            (("不限平台", "取消平台", "去掉平台", "平台不限", "取消平台限制"), ["filters.platform_include", "filters.platform_exclude"]),
            (("取消自营", "不要自营", "去掉自营", "不限自营"), ["filters.is_self_operated", "preferences.prefer_self_operated"]),
            (("取消旗舰店", "不要旗舰店", "去掉旗舰店", "取消官方店"), ["filters.is_official_store", "preferences.prefer_official_store"]),
            (("取消库存", "不限库存", "去掉库存限制"), ["filters.stock_status"]),
        ]
        for phrases, keys in clear_rules:
            if not any(phrase in text for phrase in phrases):
                continue
            for key in keys:
                if key not in cleared_fields:
                    cleared_fields.append(key)
            reasons.append(f"clears:{phrases[0]}")

    def _parse_stock(
        self,
        text: str,
        filters: ParsedQueryFilters,
        reasons: list[str],
    ) -> None:
        if any(token in text for token in ("只看有货", "有货", "现货", "不要缺货", "排除缺货")):
            filters.stock_status = "in_stock"
            reasons.append("stock_in")
        elif any(token in text for token in ("缺货", "无货")):
            filters.stock_status = "out_of_stock"
            reasons.append("stock_out")

    def _parse_store(
        self,
        text: str,
        filters: ParsedQueryFilters,
        prefs: ParsedQueryPreferences,
        reasons: list[str],
    ) -> None:
        if any(
            token in text
            for token in ("取消自营", "不要自营", "去掉自营", "不限自营", "取消旗舰店", "不要旗舰店", "去掉旗舰店", "取消官方店")
        ):
            return

        hard_self_tokens = ("必须自营", "只要自营", "仅限自营", "仅要自营", "仅自营")
        soft_self_tokens = ("优先自营", "倾向自营")
        if any(token in text for token in hard_self_tokens):
            filters.is_self_operated = True
            reasons.append("self_operated_hard")
        elif any(token in text for token in soft_self_tokens):
            prefs.prefer_self_operated = True
            reasons.append("prefer_self_operated")
        elif "自营" in text:
            filters.is_self_operated = True
            prefs.prefer_self_operated = True
            reasons.append("self_operated")

        hard_official_tokens = ("必须旗舰店", "只要旗舰店", "必须官方", "只要官方", "仅限官方", "仅要官方")
        soft_official_tokens = ("优先官方", "倾向官方", "优先旗舰店")
        official_markers = ("官方店", "旗舰店", "官方旗舰")
        if any(token in text for token in hard_official_tokens):
            filters.is_official_store = True
            reasons.append("official_store_hard")
        elif any(token in text for token in soft_official_tokens):
            prefs.prefer_official_store = True
            reasons.append("prefer_official_store")
        elif any(token in text for token in official_markers):
            filters.is_official_store = True
            prefs.prefer_official_store = True
            reasons.append("official_store")

    def _parse_condition(
        self,
        text: str,
        filters: ParsedQueryFilters,
        reasons: list[str],
    ) -> None:
        if "全新" in text:
            _unique_append(filters.condition_include, "new")
            reasons.append("condition_include:new")
        if any(token in text for token in ("不要二手", "排除二手", "非二手")):
            _unique_append(filters.condition_exclude, "used")
            _unique_append(filters.condition_exclude, "refurbished")
            reasons.append("condition_exclude:used")
        elif "二手" in text:
            _unique_append(filters.condition_include, "used")
            reasons.append("condition_include:used")

    def _parse_preferences(
        self,
        text: str,
        prefs: ParsedQueryPreferences,
        reasons: list[str],
    ) -> None:
        if any(token in text for token in ("便宜", "低价", "价格低", "性价比")):
            prefs.prefer_low_price = True
            reasons.append("prefer_low_price")
        if any(token in text for token in ("评分高", "评价好", "口碑好")):
            prefs.prefer_high_rating = True
            reasons.append("prefer_high_rating")

    def _parse_brand(self, lowered: str, original: str) -> str | None:
        for alias in sorted(self.aliases.brands.keys(), key=len, reverse=True):
            haystack = lowered if alias.isascii() else original
            needle = alias.lower() if alias.isascii() else alias
            if needle in haystack:
                return self.aliases.brands[alias]
        return None

    def _parse_color(self, original: str) -> str | None:
        for color_key in sorted(self.aliases.colors.keys(), key=len, reverse=True):
            if color_key in original:
                display, _norm = self.aliases.canonical_color(color_key)
                return display or color_key
        return None

    def _parse_attrs(
        self,
        lowered: str,
        original: str,
        attrs: dict[str, Any],
        reasons: list[str],
    ) -> None:
        brand = self._parse_brand(lowered, original)
        if brand:
            attrs["brand"] = brand
            reasons.append(f"brand:{brand}")

        model_match = re.search(
            r"(iphone\s*\d{1,2}(?:\s*pro)?(?:\s*max)?|galaxy\s*s\d{2}(?:\s*ultra)?)",
            lowered,
        )
        if model_match:
            model = " ".join(
                part.capitalize() if part not in {"pro", "max", "ultra"} else part.title()
                for part in model_match.group(1).split()
            )
            model = model.replace("Iphone", "iPhone")
            attrs["model"] = model
            reasons.append(f"model:{model}")

        storage_match = re.search(r"(\d+)\s*(gb|g|tb|t)\b", lowered)
        if storage_match:
            unit = storage_match.group(2)
            canonical_unit = "TB" if unit in {"tb", "t"} else "GB"
            attrs["storage"] = f"{storage_match.group(1)}{canonical_unit}"
            reasons.append(f"storage:{attrs['storage']}")

        color = self._parse_color(original)
        if color:
            attrs["color"] = color
            reasons.append(f"color:{color}")
