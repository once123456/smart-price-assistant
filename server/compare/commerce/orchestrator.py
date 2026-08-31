"""购买决策与平台选择编排器。"""
from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from typing import List, Optional

from compare.commerce.offer_comparator import (
    build_cross_platform_warnings,
    build_rule_platform_ai_decision,
    build_rule_purchase_decision,
    compare_offers,
    compare_task_platforms,
)
from compare.commerce.schemas import BestOfferSummary, UnifiedPlatformOffer
from compare.commerce.user_state_resolver import build_time_context, resolve_user_state
from compare.detail.product import parse_product_pk
from compare.recall.mapper import normalize_platform_key, platform_key_from_item

logger = logging.getLogger(__name__)


def _spu_offers_for_product(item: dict, spu_id: str, current_product_id: str) -> List[dict]:
    """同 SPU 下各平台 SKU 报价（含当前商品）。"""
    from compare.models import ProductSKU, ProductSPU

    current_pk = parse_product_pk(current_product_id or item.get('id', ''))
    offers = [{
        'platform_key': platform_key_from_item(item),
        'product_id': item.get('id', ''),
        'list_price': float(item.get('price') or 0),
        'shop_name': item.get('shopType') or item.get('shop_name', ''),
        'spu_id': spu_id,
        'sku_pk': current_pk,
    }]
    if not spu_id:
        return offers

    try:
        spu = ProductSPU.objects.filter(spu_id=spu_id).first()
        if not spu:
            return offers
        seen = {normalize_platform_key(o['platform_key']) for o in offers}
        for sku in ProductSKU.objects.filter(spu=spu).select_related('spu'):
            pk = normalize_platform_key(sku.platform or 'shopify')
            if pk in seen:
                continue
            seen.add(pk)
            offers.append({
                'platform_key': pk,
                'product_id': f'jd-{sku.pk}',
                'list_price': float(sku.price or 0),
                'shop_name': sku.shop_name or '',
                'spu_id': spu_id,
                'sku_pk': sku.pk,
            })
    except Exception as exc:
        logger.warning('spu offers load failed: %s', exc)
    return offers


def assemble_purchase_context(
    task_id: str,
    product_id: str,
    device_id: str = '',
    user_id: str = '',
) -> dict:
    """并行装配商品详情购买决策上下文。"""
    from compare.detail.price_trend import fetch_price_trend
    from compare.detail.product import resolve_detail_product_item

    with ThreadPoolExecutor(max_workers=3) as ex:
        f_item = ex.submit(resolve_detail_product_item, task_id, product_id)
        f_trend = ex.submit(fetch_price_trend, task_id, product_id)
        item = f_item.result()
        trend = f_trend.result()

    if not item:
        item = {
            'id': product_id,
            'title': '示例商品',
            'price': 3999.0,
            'platform': '京东',
            'spuId': '',
        }

    from compare.commerce.promotion_bootstrap import bootstrap_promotions_for_task

    bootstrap_promotions_for_task([item], device_id, task_id=task_id)
    user_state = resolve_user_state(device_id, user_id)

    spu_id = item.get('spuId') or ''
    sku_offers = _spu_offers_for_product(item, spu_id, product_id)
    offers, summary, current_offer = compare_offers(
        sku_offers,
        user_state,
        spu_id=spu_id,
        current_product_id=product_id,
    )

    if not current_offer and offers:
        current_offer = offers[0]

    cross_warnings = []
    if current_offer:
        cross_warnings = build_cross_platform_warnings(offers, current_offer, summary)

    from compare.commerce.llm_promo_context import offer_for_llm, promotion_highlights_from_offers

    offer_dicts = [o.to_dict() for o in offers]
    current_dict = current_offer.to_dict() if current_offer else {}
    return {
        'task': 'explain_best_price',
        'task_id': task_id,
        'product_id': product_id,
        'item': item,
        'trend': trend,
        'user_state': user_state.to_dict(),
        'time_context': build_time_context().to_dict(),
        'platform_offers': offer_dicts,
        'promotion_highlights': promotion_highlights_from_offers(offer_dicts),
        'current_offer': current_dict,
        'current_offer_for_llm': offer_for_llm(current_dict) if current_dict else {},
        'cross_platform_warnings': cross_warnings,
        'best_offer_summary': summary.to_dict(),
        'current_platform': platform_key_from_item(item),
    }


def assemble_platform_context(
    task_id: str,
    recall_items: List[dict],
    device_id: str = '',
    user_id: str = '',
    recall_stats: Optional[List[dict]] = None,
    *,
    offers: Optional[List[UnifiedPlatformOffer]] = None,
    summary: Optional[BestOfferSummary] = None,
) -> dict:
    """平台选择页上下文。"""
    user_state = resolve_user_state(device_id, user_id)
    if offers is None or summary is None:
        offers, summary = compare_task_platforms(recall_items, user_state)

    from compare.commerce.llm_promo_context import offers_for_llm, promotion_highlights_from_offers

    offer_dicts = [o.to_dict() for o in offers]
    return {
        'task': 'explain_platform_choice',
        'task_id': task_id,
        'user_state': user_state.to_dict(),
        'time_context': build_time_context().to_dict(),
        'platform_offers': offer_dicts,
        'platform_offers_for_llm': offers_for_llm(offer_dicts),
        'promotion_highlights': promotion_highlights_from_offers(offer_dicts),
        'best_offer_summary': summary.to_dict(),
        'recall_stats': recall_stats or [],
    }


def _unified_offers_from_dicts(offers: List[dict]) -> List[UnifiedPlatformOffer]:
    return [
        UnifiedPlatformOffer(
            platform_key=o['platform_key'],
            platform_label=o.get('platform_label', o['platform_key']),
            product_id=o.get('product_id', ''),
            list_price=o['list_price'],
            coupon_price=o.get('coupon_price'),
            final_reachable_price=o.get('final_reachable_price'),
            reachable=o.get('reachable', True),
            best_promotion_titles=o.get('best_promotion_titles', []),
            blocked_reasons=o.get('blocked_reasons', []),
            required_actions=o.get('required_actions', []),
            shop_name=o.get('shop_name', ''),
            promotions=o.get('promotions') or [],
        )
        for o in offers
    ]


def run_platform_selection_pipeline(
    task_id: str,
    recall_items: List[dict],
    recall_stats: List[dict],
    device_id: str = '',
    user_id: str = '',
    use_llm: bool = True,
    *,
    offers: Optional[List[UnifiedPlatformOffer]] = None,
    summary: Optional[BestOfferSummary] = None,
) -> tuple[dict, List[UnifiedPlatformOffer], BestOfferSummary]:
    ctx = assemble_platform_context(
        task_id,
        recall_items,
        device_id,
        user_id,
        recall_stats,
        offers=offers,
        summary=summary,
    )
    unified = offers if offers is not None else _unified_offers_from_dicts(ctx['platform_offers'])
    summary_obj = summary if summary is not None else BestOfferSummary(**ctx['best_offer_summary'])

    ai_decision = None
    if use_llm:
        try:
            from compare.llm.platform_selection.agent import run_platform_selection_agent

            ai_decision = run_platform_selection_agent(ctx)
        except Exception as exc:
            logger.warning('platform selection LLM failed: %s', exc)

    if not ai_decision:
        ai_decision = build_rule_platform_ai_decision(summary_obj, unified)

    return ai_decision, unified, summary_obj


def run_purchase_decision_pipeline(
    task_id: str,
    product_id: str,
    device_id: str = '',
    user_id: str = '',
    use_llm: bool = True,
) -> dict:
    ctx = assemble_purchase_context(task_id, product_id, device_id, user_id)
    summary_dict = ctx['best_offer_summary']
    current_offer_dict = ctx.get('current_offer') or {}

    if not current_offer_dict:
        return {
            'productId': product_id,
            'source': 'rule',
            'bestOfferSummary': summary_dict,
            'decision': {
                'decision': 'buy_now',
                'recommended_platform': ctx.get('current_platform', 'jd'),
                'summary': '暂无商品优惠数据',
                'why': [],
                'steps': [],
                'warnings': [],
            },
        }

    current_offer = UnifiedPlatformOffer(
        platform_key=current_offer_dict['platform_key'],
        platform_label=current_offer_dict.get('platform_label', ''),
        product_id=current_offer_dict.get('product_id', product_id),
        list_price=current_offer_dict['list_price'],
        coupon_price=current_offer_dict.get('coupon_price'),
        final_reachable_price=current_offer_dict.get('final_reachable_price'),
        reachable=current_offer_dict.get('reachable', True),
        best_promotion_titles=current_offer_dict.get('best_promotion_titles', []),
        blocked_reasons=current_offer_dict.get('blocked_reasons', []),
        required_actions=current_offer_dict.get('required_actions', []),
        shop_name=current_offer_dict.get('shop_name', ''),
        promotions=current_offer_dict.get('promotions') or [],
    )

    decision = None
    source = 'rule'
    if use_llm:
        try:
            from compare.llm.purchase_decision.agent import run_purchase_decision_agent

            decision = run_purchase_decision_agent(ctx)
            if decision:
                source = 'llm_v1'
        except Exception as exc:
            logger.warning('purchase decision LLM failed: %s', exc)

    if not decision:
        decision = build_rule_purchase_decision(
            current_offer,
            ctx.get('item') or {},
            ctx.get('cross_platform_warnings') or [],
        )
        source = 'rule'

    return {
        'productId': product_id,
        'source': source,
        'bestOfferSummary': summary_dict,
        'currentOffer': current_offer_dict,
        'decision': decision,
    }
