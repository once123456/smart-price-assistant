from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from rerank.normalizer.aliases import AliasRegistry
from rerank.normalizer.text_utils import clean_text, clean_text_lower, normalize_storage_token, to_slug

DEFAULT_TAXONOMY = Path(__file__).resolve().parent.parent.parent / "config" / "category_taxonomy.json"

KNOWN_BRANDS = [
    "Apple", "Huawei", "Xiaomi", "Samsung", "OPPO", "vivo",
    "Lenovo", "Dell", "Sony", "Bose", "Nike", "Adidas",
    "农夫山泉", "怡宝", "康师傅",
]

VOLUME_PATTERN = re.compile(
    r"(\d+(?:\.\d+)?)\s*(ml|mL|ML|毫升|l|L|升)",
    re.IGNORECASE,
)
STORAGE_PATTERN = re.compile(
    r"(\d+(?:\.\d+)?)\s*(tb|TB|gb|GB)\b",
    re.IGNORECASE,
)

BARCODE_KEYS = ("gtin", "ean", "upc", "barcode", "mpn", "isbn")

_ATTR_KEY_ALIASES = (
    ("spec", "spec"),
    ("storage", "storage"),
    ("规格", "spec"),
    ("颜色", "color"),
    ("color", "color"),
    ("category", "category"),
)


def first_non_empty(*values: Any) -> Any:
    for value in values:
        if value is None:
            continue
        if isinstance(value, str) and not value.strip():
            continue
        return value
    return None


def extract_barcode(source: dict[str, Any]) -> str | None:
    for key in BARCODE_KEYS:
        value = source.get(key)
        if value not in (None, ""):
            return clean_text_lower(str(value))
    return None


def _last_volume_ml(text: str) -> float | None:
    volume_ml: float | None = None
    for match in VOLUME_PATTERN.finditer(text):
        value = float(match.group(1))
        unit = match.group(2).lower()
        volume_ml = value * 1000.0 if unit in {"l", "升"} else value
    return volume_ml


class TaxonomyRegistry:
    def __init__(self, taxonomy_path: Path | str | None = None) -> None:
        path = Path(taxonomy_path) if taxonomy_path else DEFAULT_TAXONOMY
        with path.open(encoding="utf-8") as f:
            taxonomy = json.load(f)
        self._category_map: dict[tuple[str, str], tuple[str, str]] = {}
        for item in taxonomy.get("mappings", []):
            platform = clean_text_lower(item.get("platform", ""))
            category = str(item.get("platform_category", "")).strip()
            self._category_map[(platform, category)] = (
                item["internal_category_id"],
                item["internal_category"],
            )
        self._keyword_rules = taxonomy.get("keyword_rules", [])

    def resolve_category(
        self,
        platform: str,
        category: Any,
        title: str,
        notes: list[str],
    ) -> tuple[str, str, str | None]:
        platform_category_str = clean_text(str(category)) if category else None

        if platform_category_str:
            mapped = self._category_map.get((platform, platform_category_str))
            if mapped:
                notes.append(f"category mapped: {platform_category_str} -> {mapped[1]}")
                return mapped[0], mapped[1], platform_category_str

        text = f"{title} {platform_category_str or ''}"
        for rule in self._keyword_rules:
            if any(kw.lower() in text.lower() for kw in rule.get("keywords", [])):
                notes.append(f"category inferred by keyword -> {rule['internal_category']}")
                return rule["internal_category_id"], rule["internal_category"], platform_category_str

        notes.append("category fallback to unknown")
        return "cat_unknown", "未分类", platform_category_str


class AttributeNormalizer:
    """属性归一、别名映射、缺失补全、单位解析。"""

    def __init__(self, aliases: AliasRegistry | None = None) -> None:
        self.aliases = aliases or AliasRegistry()

    def complete_and_canonicalize(
        self,
        *,
        title: str,
        ocr_text: str | None,
        brand: Any,
        model: Any,
        attrs: dict[str, Any],
        notes: list[str],
    ) -> tuple[str | None, str | None, dict[str, Any], dict[str, Any]]:
        raw_attrs = dict(attrs or {})
        merged = dict(raw_attrs)
        text_pool = " ".join(
            filter(None, [title, ocr_text, " ".join(str(v) for v in raw_attrs.values())])
        )

        resolved_brand = self.aliases.canonical_brand(
            first_non_empty(brand, merged.get("brand"), merged.get("品牌"))
        )
        if not resolved_brand:
            for known in KNOWN_BRANDS:
                if known.lower() in text_pool.lower():
                    resolved_brand = self.aliases.canonical_brand(known)
                    notes.append(f"brand inferred from title: {known}")
                    break

        resolved_model = clean_text(
            str(first_non_empty(model, merged.get("model"), merged.get("型号"), merged.get("款式")) or "")
        ) or None
        if not resolved_model and resolved_brand:
            pattern = re.compile(
                re.escape(resolved_brand)
                + r"\s+(.+?)(?:\s+\d+(?:GB|TB|gb|tb|ml|ML|毫升|L|升)|\s+5G|\s*$)",
                re.I,
            )
            if match := pattern.search(text_pool):
                resolved_model = clean_text(match.group(1))
                notes.append(f"model inferred from title: {resolved_model}")

        for src_key, dst_key in _ATTR_KEY_ALIASES:
            if dst_key not in merged and merged.get(src_key):
                merged[dst_key] = merged[src_key]

        spec_raw = first_non_empty(merged.get("spec"), merged.get("storage"), merged.get("规格"))
        if spec_raw:
            merged["spec"] = clean_text(str(spec_raw))
            if storage_norm := normalize_storage_token(merged["spec"]):
                merged["storage"] = storage_norm

        color_raw = first_non_empty(merged.get("color"), merged.get("颜色"))
        color_display, color_norm = self.aliases.canonical_color(color_raw)
        if color_display:
            merged["color"] = color_display
        if color_norm:
            merged["color_norm"] = color_norm

        version_display, version_norm = self.aliases.canonical_version(merged.get("version"))
        if version_display:
            merged["version"] = version_display
        if version_norm:
            merged["version_norm"] = version_norm

        cond_display, cond_norm = self.aliases.canonical_condition(merged.get("condition"))
        if cond_display:
            merged["condition"] = cond_display
        if cond_norm:
            merged["condition_norm"] = cond_norm

        if resolved_brand:
            merged["brand"] = resolved_brand
        if resolved_model:
            merged["model"] = resolved_model
            merged["model_norm"] = to_slug(resolved_model)

        merged = self._normalize_units(merged, text_pool, title, notes)
        return resolved_brand, resolved_model, merged, raw_attrs

    @staticmethod
    def _normalize_units(
        attrs: dict[str, Any],
        text_pool: str,
        title: str,
        notes: list[str],
    ) -> dict[str, Any]:
        normalized = dict(attrs)
        volume_ml = _last_volume_ml(text_pool)
        if title:
            title_vol = _last_volume_ml(title)
            if title_vol is not None:
                volume_ml = title_vol
        if volume_ml is not None:
            normalized["volume_ml"] = round(volume_ml, 2)
            normalized["volume_display"] = (
                f"{int(volume_ml)}ml" if volume_ml < 1000 else f"{volume_ml / 1000:g}L"
            )
            notes.append(f"volume normalized to {normalized['volume_display']}")

        for match in STORAGE_PATTERN.finditer(text_pool):
            value = float(match.group(1))
            unit = match.group(2).upper()
            storage_gb = value * 1024.0 if unit == "TB" else value
            normalized["storage_gb"] = round(storage_gb, 2)
            normalized["storage_display"] = (
                f"{int(storage_gb)}GB" if storage_gb < 1024 else f"{storage_gb / 1024:g}TB"
            )
            if not normalized.get("storage"):
                normalized["storage"] = normalized["storage_display"].lower()
            notes.append(f"storage normalized to {normalized['storage_display']}")
            break

        return normalized
