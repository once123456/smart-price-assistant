"""优惠归并比较器。"""
from __future__ import annotations

from typing import List, Optional

from compare.commerce.schemas import BestOfferSummary, UnifiedPlatformOffer, UserStateSummary
from compare.commerce.unified_reader import compute_offer_for_sku, fetch_promotions_for_spu
from compare.recall.mapper import normalize_platform_key, platform_label_from_key


def _offer_from_dict(d: dict) -> UnifiedPlatformOffer:
    return UnifiedPlatformOffer(
        platform_key=d['platform_key'],
        platform_label=d.get('platform_label') or platform_label_from_key(d['platform_key']),
        product_id=d.get('product_id', ''),
        list_price=float(d['list_price']),
        coupon_price=d.get('coupon_price'),
        final_reachable_price=d.get('final_reachable_price'),
        reachable=bool(d.get('reachable', True)),
        best_promotion_titles=d.get('best_promotion_titles') or [],
        blocked_reasons=d.get('blocked_reasons') or [],
        required_actions=d.get('required_actions') or [],
        shop_name=d.get('shop_name', ''),
        promotions=d.get('promotions') or [],
    )


def compare_offers(
    sku_offers: List[dict],
    user_state: UserStateSummary,
    spu_id: str = '',
    current_product_id: str = '',
) -> tuple[List[UnifiedPlatformOffer], BestOfferSummary, Optional[UnifiedPlatformOffer]]:
    """
    sku_offers: [{platform_key, product_id, list_price, shop_name, spu_id?, sku_pk?}, ...]
    返回 (全部 offers, 汇总, 当前商品 offer)
    """
    promotions_by_spu: dict[str, list] = {}
    unified: list[UnifiedPlatformOffer] = []

    def _promotions_for_spu(sid: str) -> list | None:
        if not sid:
            return None
        if sid not in promotions_by_spu:
            promotions_by_spu[sid] = fetch_promotions_for_spu(sid)
        return promotions_by_spu[sid]

    for raw in sku_offers:
        sid = raw.get('spu_id') or spu_id
        computed = compute_offer_for_sku(
            platform_key=raw['platform_key'],
            product_id=raw['product_id'],
            list_price=float(raw['list_price']),
            shop_name=raw.get('shop_name', ''),
            spu_id=sid,
            sku_pk=raw.get('sku_pk'),
            user_state=user_state,
            promotions=_promotions_for_spu(sid),
        )
        unified.append(_offer_from_dict(computed))

    current_offer = None
    if current_product_id:
        current_offer = next(
            (o for o in unified if o.product_id == current_product_id),
            unified[0] if unified else None,
        )
    elif unified:
        current_offer = unified[0]

    if not unified:
        empty = BestOfferSummary('', 0.0, 0.0, [])
        return unified, empty, current_offer

    theoretical_sorted = sorted(
        unified,
        key=lambda o: (o.coupon_price if o.coupon_price is not None else o.list_price),
    )
    reachable_sorted = sorted(
        unified,
        key=lambda o: o.final_reachable_price if o.final_reachable_price is not None else o.list_price,
    )

    best_theo = theoretical_sorted[0]
    best_reach = reachable_sorted[0]

    comparison = []
    for o in unified:
        theo = o.coupon_price if o.coupon_price is not None else o.list_price
        final = o.final_reachable_price if o.final_reachable_price is not None else o.list_price
        item = {
            'platform': o.platform_key,
            'final_price': round(final, 2),
            'theoretical_price': round(theo, 2),
            'reachable': o.reachable,
        }
        if not o.reachable and o.blocked_reasons:
            item['reason'] = o.blocked_reasons[0]
        comparison.append(item)

    summary = BestOfferSummary(
        recommended_platform=best_reach.platform_key,
        best_theoretical_price=round(
            best_theo.coupon_price if best_theo.coupon_price is not None else best_theo.list_price,
            2,
        ),
        best_reachable_price=round(
            best_reach.final_reachable_price
            if best_reach.final_reachable_price is not None
            else best_reach.list_price,
            2,
        ),
        comparison=comparison,
    )
    return unified, summary, current_offer


def build_cross_platform_warnings(
    offers: List[UnifiedPlatformOffer],
    current_offer: UnifiedPlatformOffer,
    summary: BestOfferSummary,
) -> list[str]:
    """其他平台更低价但当前用户不可达时的提示。"""
    warnings = []
    cur_final = current_offer.final_reachable_price or current_offer.list_price
    for o in offers:
        if o.platform_key == current_offer.platform_key:
            continue
        theo = o.coupon_price if o.coupon_price is not None else o.list_price
        if theo < cur_final - 0.01:
            if o.blocked_reasons:
                warnings.append(
                    f'{o.platform_label} 理论 ¥{theo:.0f} 更低，但{o.blocked_reasons[0]}',
                )
            elif o.final_reachable_price and o.final_reachable_price < cur_final - 0.01:
                warnings.append(
                    f'{o.platform_label} 可达价 ¥{o.final_reachable_price:.0f} 更低，可考虑换平台',
                )
    if (
        summary.recommended_platform
        and summary.recommended_platform != current_offer.platform_key
        and summary.best_reachable_price < cur_final - 0.01
    ):
        label = platform_label_from_key(summary.recommended_platform)
        msg = f'{label} 全平台可达最低价 ¥{summary.best_reachable_price:.0f}，低于当前商品'
        if msg not in warnings:
            warnings.append(msg)
    return warnings[:3]


def compare_task_platforms(
    items: List[dict],
    user_state: UserStateSummary,
) -> tuple[List[UnifiedPlatformOffer], BestOfferSummary]:
    """Task 级：每平台取最低价 SKU 做比较。"""
    from collections import defaultdict

    from compare.detail.product import parse_product_pk
    from compare.recall.mapper import platform_key_from_item

    by_platform: dict[str, list] = defaultdict(list)
    for it in items:
        pk = platform_key_from_item(it)
        by_platform[pk].append(it)

    sku_offers = []
    for pk, group in by_platform.items():
        best = min(group, key=lambda x: float(x.get('price') or 0))
        sku_offers.append({
            'platform_key': pk,
            'product_id': best.get('id', ''),
            'list_price': float(best.get('price') or 0),
            'shop_name': best.get('shopType') or best.get('shop_name', ''),
            'spu_id': best.get('spuId') or '',
            'sku_pk': parse_product_pk(best.get('id', '')),
        })

    offers, summary, _ = compare_offers(sku_offers, user_state)
    return offers, summary


def _promotion_titles_from_offer(offer: UnifiedPlatformOffer) -> list[str]:
    titles = list(offer.best_promotion_titles or [])
    if titles:
        return titles
    for p in offer.promotions or []:
        if isinstance(p, dict):
            title = (p.get('title') or '').strip()
            if title and (p.get('usable') or p.get('effective_status') == 'active'):
                titles.append(title)
        elif getattr(p, 'title', None):
            titles.append(str(p.title))
    return titles[:3]


def build_rule_purchase_decision(
    current_offer: UnifiedPlatformOffer,
    item: dict,
    cross_warnings: list[str],
) -> dict:
    """规则兜底：仅为当前正在查看的商品生成购买步骤。"""
    pk = current_offer.platform_key
    label = platform_label_from_key(pk)
    promo_titles = _promotion_titles_from_offer(current_offer)
    shop = (
        current_offer.shop_name
        or item.get('shopType')
        or item.get('shop_name')
        or label
    )
    list_price = current_offer.list_price
    final_price = current_offer.final_reachable_price or list_price

    if promo_titles:
        summary = (
            f'购买当前{label}商品（{shop}），标价 ¥{list_price:.0f} → 预计到手 ¥{final_price:.0f}'
            f'（{"、".join(promo_titles[:2])}）'
        )
    else:
        summary = (
            f'购买当前{label}商品（{shop}），现价 ¥{list_price:.0f}'
            + ('，暂无可用优惠券' if not current_offer.required_actions else '')
        )

    why = []
    if promo_titles:
        why.append(f'可用优惠：{"、".join(promo_titles[:2])}')
    if current_offer.required_actions:
        why.append('完成以下步骤后可享优惠价')
    elif final_price < list_price - 0.01:
        why.append(f'预计可省 ¥{list_price - final_price:.0f}')
    else:
        why.append('按当前标价购买即可')

    steps = [
        {
            'order': 1,
            'title': f'打开{label}商品页',
            'detail': f'确认是「{item.get("title") or "目标商品"}」及店铺「{shop}」。',
        },
    ]
    order = 2
    for act in current_offer.required_actions[:3]:
        steps.append({
            'order': order,
            'title': act,
            'detail': '完成后再回到商品页或结算页，确认优惠已生效。',
        })
        order += 1

    if promo_titles or current_offer.required_actions:
        steps.append({
            'order': order,
            'title': '结算前确认优惠已勾选',
            'detail': '检查券后价与满减是否与预计一致。',
        })
        order += 1

    steps.append({
        'order': order,
        'title': '确认订单并支付',
        'detail': f'预计到手价 ¥{final_price:.0f}。',
    })

    return {
        'decision': 'buy_now',
        'recommended_platform': pk,
        'summary': summary,
        'why': why[:4],
        'steps': steps[:5],
        'warnings': cross_warnings[:3],
    }


def build_rule_platform_ai_decision(summary: BestOfferSummary, offers: List[UnifiedPlatformOffer]) -> dict:
    pk = summary.recommended_platform
    label = platform_label_from_key(pk) if pk else ''
    rec = next((o for o in offers if o.platform_key == pk), None)
    promo_line = ''
    if rec and rec.best_promotion_titles:
        promo_line = f'（{"、".join(rec.best_promotion_titles[:2])}）'
    elif rec and rec.required_actions:
        promo_line = f'（{"；".join(rec.required_actions[:2])}）'

    why = [f'{label} 可达最低价 ¥{summary.best_reachable_price:.0f}{promo_line}']
    if rec and rec.list_price and rec.final_reachable_price:
        savings = rec.list_price - rec.final_reachable_price
        if savings > 0.01:
            why.append(f'{label} 预计可省 ¥{savings:.0f}')

    for o in offers:
        if o.platform_key == pk:
            continue
        if o.best_promotion_titles:
            why.append(f'{o.platform_label} 另有优惠：{"、".join(o.best_promotion_titles[:2])}')
            if len(why) >= 4:
                break

    warnings = []
    for o in offers:
        theo = o.coupon_price if o.coupon_price is not None else o.list_price
        reach = o.final_reachable_price if o.final_reachable_price is not None else o.list_price
        if theo < reach - 0.01 and o.blocked_reasons:
            warnings.append(f'{o.platform_label} 理论 ¥{theo:.0f} 更低，但{o.blocked_reasons[0]}')
        elif o.required_actions and not o.reachable:
            warnings.append(f'{o.platform_label} 需{"、".join(o.required_actions[:2])}后才可达优惠价')
    return {
        'recommended_platform': pk,
        'summary': (
            f'建议优先浏览 {label}，当前可达最优价 ¥{summary.best_reachable_price:.0f}'
            + (f'，可用{"、".join(rec.best_promotion_titles[:2])}' if rec and rec.best_promotion_titles else '')
        ),
        'why': why[:4],
        'warnings': warnings[:3],
    }
