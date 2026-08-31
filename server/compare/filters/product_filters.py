"""客户端 ProductFilters ↔ 列表过滤 / rec query.filters（单一实现）。

筛选分轨（sort=recommend 且 rec 成功时）：
| 字段 | rec query.filters | rec 后 apply_adapter_post_filters | recall apply_product_filters |
|------|-------------------|-----------------------------------|------------------------------|
| minPrice / maxPrice | 是 | 是（防止 adapter 扁平化时“漏删”） | 是（回退/非 recommend） |
| shop | 是（seller_include） | 是 | 是 |
| isSelfOperated | 是 | 是 | 是 |
| minRating | 否 | 是 | 是 |
| keyword / color | 否（structured 仅辅助） | 是 | 是 |
| excludeBrands | 否 | 是 | 是 |

列表 NL 仅在 nl-filter Agent 解析；本模块不再把识图标题写入 ocr_text，避免 vendor QueryFilterParser 二次解析。
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

_GENDER_FEMALE = re.compile(r'女|女生|女款')
_GENDER_MALE = re.compile(r'男|男生|男款|男女')


def _item_title(item: dict) -> str:
    return (item.get('title') or item.get('name') or '').strip()


def _item_brand(item: dict) -> str:
    return (item.get('brand') or '').strip()


def _matches_keyword(title: str, keyword: str) -> bool:
    if not keyword:
        return True
    if keyword == '女':
        return bool(_GENDER_FEMALE.search(title))
    if keyword == '男':
        return bool(_GENDER_MALE.search(title))
    return keyword in title


def _is_self_operated_item(item: dict) -> bool:
    shop = (item.get('shopType') or '').strip()
    tags = item.get('tags') or []
    return '自营' in shop or any('自营' in str(t) for t in tags)


def filter_by_platform(items: list, platform_key: Optional[str]) -> list:
    """按 platformKey 过滤 SKU 行（单平台）。"""
    if not platform_key:
        return items
    return filter_by_platforms(items, [platform_key])


def filter_by_platforms(items: list, platform_keys: Optional[list]) -> list:
    """按多个 platformKey 过滤 SKU 行。"""
    if not platform_keys:
        return items
    from compare.recall.mapper import normalize_platform_key, platform_key_from_item

    keys = {normalize_platform_key(str(k)) for k in platform_keys if str(k).strip()}
    if not keys:
        return items
    return [it for it in items if platform_key_from_item(it) in keys]


def apply_product_filters(items: list, filters: Optional[dict]) -> list:
    """应用客户端 filters；与 NL Agent / nl_tools 及 client mocks 字段对齐。"""
    if not filters:
        return items

    min_p = filters.get('minPrice')
    max_p = filters.get('maxPrice')
    shop = (filters.get('shop') or '').strip()
    color = (filters.get('color') or '').strip()
    keyword = (filters.get('keyword') or '').strip()
    min_rating = filters.get('minRating')
    require_self = filters.get('isSelfOperated') is True
    brand_f = (filters.get('brand') or '').strip()
    storage_f = (filters.get('storage') or '').strip()
    exclude_brands = filters.get('excludeBrands') or []
    if isinstance(exclude_brands, str):
        exclude_brands = [exclude_brands]
    exclude_lower = [str(b).strip().lower() for b in exclude_brands if str(b).strip()]

    out = []
    for it in items:
        price = float(it.get('price') or 0)
        if min_p is not None and price < float(min_p):
            continue
        if max_p is not None and price > float(max_p):
            continue
        if shop and shop not in (it.get('shopType') or ''):
            continue
        if require_self and not _is_self_operated_item(it):
            continue
        title = _item_title(it)
        brand = _item_brand(it)
        if brand_f and brand_f not in brand and brand_f not in title:
            continue
        if storage_f and storage_f not in title:
            continue
        if color and color not in title:
            continue
        if keyword and not _matches_keyword(title, keyword):
            continue
        if min_rating is not None and float(it.get('rating') or 0) < float(min_rating):
            continue
        if exclude_lower:
            brand_l = _item_brand(it).lower()
            title_l = title.lower()
            if any(ex in brand_l or ex in title_l for ex in exclude_lower):
                continue
        out.append(it)
    return out


def client_filters_to_rec(filters: Optional[dict]) -> dict:
    """客户端 ProductFilters → rec query.filters（不含 adapter 专用键）。"""
    if not filters:
        return {}
    out: Dict[str, Any] = {}
    min_p = filters.get('minPrice')
    max_p = filters.get('maxPrice')
    if min_p is not None:
        out['min_price'] = float(min_p)
    if max_p is not None:
        out['max_price'] = float(max_p)
    shop = (filters.get('shop') or '').strip()
    if shop:
        out['seller_include'] = [shop]
    if filters.get('isSelfOperated') is True:
        out['is_self_operated'] = True
    platform_include = filters.get('platformInclude') or filters.get('platform_include')
    platform = (filters.get('platform') or '').strip()
    if isinstance(platform_include, list):
        from compare.recall.mapper import normalize_platform_key

        keys = [
            normalize_platform_key(str(p))
            for p in platform_include
            if str(p).strip()
        ]
        if keys:
            out['platform_include'] = keys
    elif platform:
        from compare.recall.mapper import normalize_platform_key

        out['platform_include'] = [normalize_platform_key(platform)]
    return out


def extract_adapter_meta(filters: Optional[dict]) -> dict:
    """rec 成功后仍需在适配层后处理的 filters。

    说明：即便部分字段已映射进 rec query.filters（如 min/max price），仍会在 adapter
    侧再应用一次，避免“引擎约束过滤后，adapter 扁平化把未入选候选追加回来”导致过滤失效。
    """
    if not filters:
        return {}
    meta: Dict[str, Any] = {}
    min_p = filters.get('minPrice')
    max_p = filters.get('maxPrice')
    if min_p is not None:
        meta['min_price'] = float(min_p)
    if max_p is not None:
        meta['max_price'] = float(max_p)
    shop = (filters.get('shop') or '').strip()
    if shop:
        meta['shop'] = shop
    min_rating = filters.get('minRating')
    if min_rating is not None:
        meta['min_rating'] = float(min_rating)
    exclude_brands = filters.get('excludeBrands') or []
    if isinstance(exclude_brands, str):
        exclude_brands = [exclude_brands]
    brands = [str(b).strip() for b in exclude_brands if str(b).strip()]
    if brands:
        meta['exclude_brands'] = brands
    keyword = (filters.get('keyword') or '').strip()
    color_f = (filters.get('color') or '').strip()
    if keyword:
        meta['keyword'] = keyword
    if color_f:
        meta['color'] = color_f
    brand_f = (filters.get('brand') or '').strip()
    storage_f = (filters.get('storage') or '').strip()
    if brand_f:
        meta['brand'] = brand_f
    if storage_f:
        meta['storage'] = storage_f
    if filters.get('isSelfOperated') is True:
        meta['is_self_operated'] = True
    return meta


def apply_adapter_post_filters(items: list, adapter_meta: Optional[dict]) -> list:
    """rec 重排后在适配层应用 filters（包含补漏过滤）。"""
    if not adapter_meta or not items:
        return items
    partial: Dict[str, Any] = {}
    if adapter_meta.get('min_price') is not None:
        partial['minPrice'] = adapter_meta['min_price']
    if adapter_meta.get('max_price') is not None:
        partial['maxPrice'] = adapter_meta['max_price']
    if adapter_meta.get('shop'):
        partial['shop'] = adapter_meta['shop']
    if adapter_meta.get('min_rating') is not None:
        partial['minRating'] = adapter_meta['min_rating']
    if adapter_meta.get('exclude_brands'):
        partial['excludeBrands'] = adapter_meta['exclude_brands']
    if adapter_meta.get('keyword'):
        partial['keyword'] = adapter_meta['keyword']
    if adapter_meta.get('color'):
        partial['color'] = adapter_meta['color']
    if adapter_meta.get('brand'):
        partial['brand'] = adapter_meta['brand']
    if adapter_meta.get('storage'):
        partial['storage'] = adapter_meta['storage']
    if adapter_meta.get('is_self_operated'):
        partial['isSelfOperated'] = True
    if not partial:
        return items
    return apply_product_filters(items, partial)


def merge_filter_keywords_into_structured(
    structured: dict,
    filters: Optional[dict],
) -> dict:
    """将 keyword/color 并入 structured_attrs（供打分/分桶，不触发 NL parser）。"""
    merged = dict(structured or {})
    flt = filters or {}
    keyword = (flt.get('keyword') or '').strip()
    color_f = (flt.get('color') or '').strip()
    if keyword:
        merged['search_keyword'] = keyword
    if color_f and not merged.get('color'):
        merged['color'] = color_f
    return {k: v for k, v in merged.items() if v is not None}


def merge_query_item_into_structured(
    structured: dict,
    query_item: Optional[dict],
) -> dict:
    """识图标题写入 structured_attrs.title，不写入 query.ocr_text。"""
    merged = dict(structured or {})
    qi = query_item or {}
    title = (qi.get('title') or qi.get('searchKey') or '').strip()
    if title:
        merged['title'] = title
    return merged


def merge_supplement_into_structured(
    structured: dict,
    supplement: Optional[dict],
) -> dict:
    """将 supplement 中的属性与偏好并入 structured_attrs（不传 raw_text）。"""
    merged = dict(structured or {})
    sup = supplement or {}
    for key in ('brand', 'color', 'storage', 'spec', 'model'):
        val = (sup.get(key) or '').strip() if isinstance(sup.get(key), str) else sup.get(key)
        if val and not merged.get(key):
            merged[key] = val
    prefs = sup.get('preferences')
    if isinstance(prefs, dict) and prefs:
        merged['nl_preferences'] = prefs
    keywords = sup.get('keywords')
    if isinstance(keywords, list) and keywords:
        merged['nl_keywords'] = keywords
    return merged


def _pref_active(prefs: dict, key: str, *, threshold: float = 0.5) -> bool:
    try:
        return float(prefs.get(key) or 0) >= threshold
    except (TypeError, ValueError):
        return False


def supplement_to_rec_preferences(supplement: Optional[dict]) -> dict:
    """将 supplement.preferences 映射为 rec QueryPreferences 字段（vendor RuleScorer）。"""
    prefs = (supplement or {}).get('preferences') or {}
    if not isinstance(prefs, dict):
        return {}
    out: Dict[str, Any] = {}
    if _pref_active(prefs, 'value_for_money'):
        out['prefer_low_price'] = True
        out['prefer_high_rating'] = True
    if _pref_active(prefs, 'gift'):
        out['prefer_high_rating'] = True
        out['prefer_official_store'] = True
    if _pref_active(prefs, 'self_operated'):
        out['prefer_self_operated'] = True
    # lightweight / camera_focus 由 preference_boost 处理（vendor 无对应字段）
    return out
