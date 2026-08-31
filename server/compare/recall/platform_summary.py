"""平台总结层：recall 后按 platform 聚合统计与规则排名（不 rerank）。"""
from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING, Mapping

from django.conf import settings

from compare.recall.mapper import (
    normalize_platform_key,
    platform_key_from_item,
    platform_label_from_key,
)

if TYPE_CHECKING:
    from compare.commerce.schemas import UnifiedPlatformOffer

HIGH_CONFIDENCE_THRESHOLD = float(
    getattr(settings, 'PLATFORM_SUMMARY_HIGH_CONFIDENCE', 0.75)
)

_EMPTY_DISCOUNT = {
    'hasCoupon': False,
    'maxSavings': 0.0,
    'discountTags': [],
}


def _discount_from_offer(offer: 'UnifiedPlatformOffer | dict | None') -> dict:
    """从 commerce 层 UnifiedPlatformOffer 映射卡片折扣字段。"""
    if offer is None:
        return dict(_EMPTY_DISCOUNT)

    if hasattr(offer, 'list_price'):
        list_price = float(offer.list_price)
        final = (
            float(offer.final_reachable_price)
            if offer.final_reachable_price is not None
            else list_price
        )
        titles = list(offer.best_promotion_titles or [])
        actions = list(offer.required_actions or [])
    else:
        list_price = float(offer.get('list_price') or 0)
        final_raw = offer.get('final_reachable_price')
        final = float(final_raw) if final_raw is not None else list_price
        titles = list(offer.get('best_promotion_titles') or [])
        actions = list(offer.get('required_actions') or [])

    max_savings = round(max(0.0, list_price - final), 2)
    tags: list[str] = []
    for title in titles[:3]:
        text = str(title).strip()
        if text and text not in tags:
            tags.append(text[:24])
    if not tags and actions:
        if any('领取' in str(a) for a in actions):
            tags.append('需领券')
    has_coupon = max_savings > 0 or bool(titles) or bool(actions)
    return {
        'hasCoupon': has_coupon,
        'maxSavings': max_savings,
        'discountTags': tags,
    }


def _is_official_item(item: dict) -> bool:
    shop = (item.get('shopType') or '').strip()
    tags = item.get('tags') or []
    return (
        '自营' in shop
        or '旗舰' in shop
        or any('自营' in str(t) or '旗舰' in str(t) for t in tags)
    )


def group_items_by_platform(items: list[dict]) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for it in items:
        key = platform_key_from_item(it)
        groups[key].append(it)
    return dict(groups)


def _price_band(min_price: float, all_mins: list[float]) -> str:
    if not all_mins:
        return '居中'
    lowest = min(all_mins)
    if min_price <= lowest * 1.02:
        return '偏低'
    avg_min = sum(all_mins) / len(all_mins)
    if min_price <= avg_min:
        return '居中'
    return '偏高'


def _build_platform_summary(
    platform_key: str,
    platform_items: list[dict],
    *,
    global_min_price: float,
    max_recall_count: int,
    all_min_prices: list[float],
    platform_offer: 'UnifiedPlatformOffer | dict | None' = None,
) -> dict:
    prices = [float(it.get('price') or 0) for it in platform_items]
    min_price = min(prices) if prices else 0.0
    avg_price = round(sum(prices) / len(prices), 2) if prices else 0.0
    high_conf = sum(
        1
        for it in platform_items
        if float(it.get('recallScore') or 0) >= HIGH_CONFIDENCE_THRESHOLD
    )
    discount = _discount_from_offer(platform_offer)
    official_ratio = (
        sum(1 for it in platform_items if _is_official_item(it)) / len(platform_items)
        if platform_items
        else 0.0
    )

    tags: list[str] = []
    if min_price <= global_min_price * 1.01:
        tags.append('低价优先')
    if len(platform_items) >= max(1, max_recall_count - 1):
        tags.append('选择多')
    if official_ratio >= 0.4:
        tags.append('自营稳')
    if discount['maxSavings'] >= 60 or len(discount['discountTags']) >= 2:
        tags.append('折扣强')

    price_rank = sorted(all_min_prices).index(min_price) + 1 if all_min_prices else 1
    recall_norm = len(platform_items) / max_recall_count if max_recall_count else 0
    price_norm = 1.0 - (min_price - global_min_price) / max(global_min_price, 1) * 0.5
    price_norm = max(0.0, min(1.0, price_norm))
    discount_norm = min(1.0, discount['maxSavings'] / 100.0)
    tag_norm = min(1.0, len(tags) / 4.0)
    high_conf_norm = high_conf / max(len(platform_items), 1)

    score = round(
        0.35 * price_norm
        + 0.25 * recall_norm
        + 0.25 * discount_norm
        + 0.15 * tag_norm
        + 0.05 * high_conf_norm,
        4,
    )

    return {
        'platformKey': platform_key,
        'platformLabel': platform_label_from_key(platform_key),
        'recallCount': len(platform_items),
        'highConfidenceCount': high_conf,
        'minPrice': min_price,
        'avgPrice': avg_price,
        'priceBand': _price_band(min_price, all_min_prices),
        'priceRank': price_rank,
        'hasCoupon': discount['hasCoupon'],
        'maxSavings': discount['maxSavings'],
        'discountTags': discount['discountTags'],
        'tags': tags,
        'score': score,
        'rank': 0,
        'recommendReason': '',
    }


def _offer_compare_price(offer: 'UnifiedPlatformOffer | dict | None') -> float:
    """平台比价用有效价：优先可达券后价，否则标价 / 召回最低价。"""
    if offer is None:
        return float('inf')
    if hasattr(offer, 'final_reachable_price'):
        final = offer.final_reachable_price
        listing = offer.list_price
    else:
        final = offer.get('final_reachable_price')
        listing = offer.get('list_price')
    if final is not None:
        return float(final)
    if listing is not None:
        return float(listing)
    return float('inf')


def _assign_ranks(
    summaries: list[dict],
    offers_map: Mapping[str, 'UnifiedPlatformOffer | dict'] | None = None,
) -> list[dict]:
    offers_map = offers_map or {}

    def _sort_key(s: dict) -> tuple:
        offer = offers_map.get(s['platformKey'])
        effective = _offer_compare_price(offer)
        if effective == float('inf'):
            effective = float(s.get('minPrice') or 0)
        s['effectivePrice'] = round(effective, 2)
        return (effective, float(s.get('minPrice') or 0), -int(s.get('recallCount') or 0))

    ranked = sorted(summaries, key=_sort_key)
    for i, s in enumerate(ranked, start=1):
        s['rank'] = i
        label = s['platformLabel']
        effective = s.get('effectivePrice', s['minPrice'])
        if i == 1:
            s['recommendReason'] = (
                f'建议优先去 {label} 浏览：当前全网最低价 ¥{effective}，'
                f'召回 {s["recallCount"]} 件相关商品。'
            )
        else:
            s['recommendReason'] = (
                f'{label} 最低价 ¥{effective}，召回 {s["recallCount"]} 件，'
                f'可作为备选入口对比浏览。'
            )
    return ranked


def reorder_platforms(
    platforms: list[dict],
    recommended_key: str,
) -> list[dict]:
    """将推荐平台置于列表首位，便于选择页默认展示最低价平台。"""
    key = (recommended_key or '').strip()
    if not key or not platforms:
        return platforms
    idx = next(
        (i for i, p in enumerate(platforms) if p.get('platformKey') == key),
        -1,
    )
    if idx <= 0:
        return platforms
    head = platforms[idx]
    rest = [p for i, p in enumerate(platforms) if i != idx]
    ordered = [head, *rest]
    for i, p in enumerate(ordered, start=1):
        p['rank'] = i
    return ordered


def build_platform_summary(
    task_id: str,
    items: list[dict],
    platform_offers: Mapping[str, 'UnifiedPlatformOffer | dict'] | None = None,
) -> dict:
    """从 recall 扁平列表生成平台总结响应。"""
    offers_map = platform_offers or {}
    groups = group_items_by_platform(items)
    if not groups:
        return {
            'taskId': task_id,
            'totalSkuCount': 0,
            'platforms': [],
            'recommendedPlatformKey': '',
        }

    all_min_prices = [
        min(float(it.get('price') or 0) for it in grp) for grp in groups.values()
    ]
    global_min = min(all_min_prices) if all_min_prices else 0.0
    max_recall = max(len(grp) for grp in groups.values())

    summaries = [
        _build_platform_summary(
            key,
            grp,
            global_min_price=global_min,
            max_recall_count=max_recall,
            all_min_prices=all_min_prices,
            platform_offer=offers_map.get(key),
        )
        for key, grp in groups.items()
    ]
    platforms = _assign_ranks(summaries, offers_map)
    recommended = platforms[0]['platformKey'] if platforms else ''

    return {
        'taskId': task_id,
        'totalSkuCount': len(items),
        'platforms': platforms,
        'recommendedPlatformKey': recommended,
    }


def normalize_platform_filter(raw: str | None) -> str:
    """客户端 platform 参数规范化。"""
    return normalize_platform_key(raw)
