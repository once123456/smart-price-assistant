"""将 UnifiedPlatformOffer 压缩为 Agent 可读的优惠摘要。"""
from __future__ import annotations

from typing import Any, Dict, List


def _promo_row(p: dict) -> dict:
    return {
        'title': p.get('title'),
        'discount_amount': p.get('discount_amount'),
        'threshold_amount': p.get('threshold_amount'),
        'usable': p.get('usable'),
        'claimed': p.get('claimed'),
        'is_claim_required': p.get('is_claim_required'),
        'required_action': p.get('required_action'),
        'blocked_reason': p.get('blocked_reason'),
        'effective_status': p.get('effective_status'),
    }


def offer_for_llm(offer: dict | Any) -> dict:
    """单平台 offer → LLM 输入（含 promotions 列表）。"""
    if hasattr(offer, 'to_dict'):
        d = offer.to_dict()
    else:
        d = dict(offer or {})

    promos = list(d.get('promotions') or [])
    usable = [p for p in promos if p.get('usable')]

    return {
        'platform_key': d.get('platform_key'),
        'platform_label': d.get('platform_label'),
        'product_id': d.get('product_id'),
        'shop_name': d.get('shop_name'),
        'list_price': d.get('list_price'),
        'coupon_price': d.get('coupon_price'),
        'final_reachable_price': d.get('final_reachable_price'),
        'reachable': d.get('reachable'),
        'best_promotion_titles': d.get('best_promotion_titles') or [],
        'required_actions': d.get('required_actions') or [],
        'blocked_reasons': d.get('blocked_reasons') or [],
        'promotions': [_promo_row(p) for p in promos[:10]],
        'usable_promotion_count': len(usable),
        'savings': round(
            max(0.0, float(d.get('list_price') or 0) - float(d.get('final_reachable_price') or d.get('list_price') or 0)),
            2,
        ),
    }


def offers_for_llm(offers: List[dict | Any]) -> List[dict]:
    return [offer_for_llm(o) for o in (offers or [])]


def promotion_highlights_from_offers(offers: List[dict | Any]) -> List[dict]:
    """各平台一行优惠摘要，供 Agent 快速引用。"""
    rows = []
    for o in offers or []:
        snap = offer_for_llm(o)
        titles = snap.get('best_promotion_titles') or []
        promo_titles = [
            p.get('title') for p in (snap.get('promotions') or [])
            if p.get('usable') or p.get('title')
        ][:3]
        rows.append({
            'platform_key': snap.get('platform_key'),
            'platform_label': snap.get('platform_label'),
            'list_price': snap.get('list_price'),
            'final_reachable_price': snap.get('final_reachable_price'),
            'savings': snap.get('savings'),
            'best_promotion_titles': titles or promo_titles,
            'required_actions': snap.get('required_actions'),
            'usable_promotion_count': snap.get('usable_promotion_count'),
        })
    return rows
