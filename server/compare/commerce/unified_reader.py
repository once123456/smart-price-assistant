"""五平台优惠表统一读取层。"""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from compare.commerce.schemas import PromotionOption, UserStateSummary, promo_state_key
from compare.models import PLATFORM_PROMOTION_MODELS, PLATFORM_PROMOTION_TABLES, PromotionBase
from compare.recall.mapper import normalize_platform_key, platform_label_from_key


def _effective_status(promo: PromotionBase, now: datetime) -> str:
    if promo.status == PromotionBase.STATUS_EXPIRED:
        return 'expired'
    if promo.status == PromotionBase.STATUS_UPCOMING:
        return 'upcoming'
    if promo.end_at < now:
        return 'expired'
    if promo.start_at > now:
        return 'upcoming'
    return 'active'


def _promo_matches_sku(promo_sku_id: int | None, sku_pk: int | None) -> bool:
    if promo_sku_id is None:
        return True
    if sku_pk is None:
        return True
    return int(promo_sku_id) == int(sku_pk)


def fetch_promotions_for_product(
    spu_id: str,
    platform_key: str,
    sku_pk: int | None = None,
) -> list:
    """读取当前商品可用的优惠活动（SPU 级 + SKU 级）。"""
    from django.utils import timezone

    if not spu_id:
        return []

    now = timezone.now()
    pk = normalize_platform_key(platform_key)
    model = PLATFORM_PROMOTION_MODELS.get(pk)
    if not model:
        return []
    table = PLATFORM_PROMOTION_TABLES[pk]
    out = []
    for promo in model.objects.filter(spu_id=spu_id, platform_key=pk):
        if not _promo_matches_sku(promo.sku_id, sku_pk):
            continue
        eff = _effective_status(promo, now)
        out.append({
            'platform_key': pk,
            'promotion_model': table,
            'promotion_id': promo.pk,
            'promotion_type': promo.promotion_type,
            'title': promo.title,
            'discount_amount': float(promo.discount_amount or 0),
            'threshold_amount': promo.threshold_amount,
            'is_claim_required': promo.is_claim_required,
            'is_member_only': promo.is_member_only,
            'is_new_user_only': promo.is_new_user_only,
            'is_stackable': promo.is_stackable,
            'effective_status': eff,
            'sku_id': promo.sku_id,
        })
    return out


def fetch_promotions_for_spu(spu_id: str, platform_key: Optional[str] = None) -> list:
    """读取指定 SPU 在各平台的优惠活动（task 级聚合用）。"""
    if not spu_id:
        return []
    keys = [platform_key] if platform_key else list(PLATFORM_PROMOTION_MODELS.keys())
    out = []
    for pk in keys:
        out.extend(fetch_promotions_for_product(spu_id, pk, sku_pk=None))
    return out


def _effective_subtotal(user_state: UserStateSummary, list_price: float) -> float:
    """单件购买场景：满减门槛按标价与购物车金额较大值判断。"""
    return max(float(user_state.cart_subtotal or 0), float(list_price or 0))


def _user_promo_eligible(
    promo: dict,
    user_state: UserStateSummary,
    user_states_map: dict,
    list_price: float,
) -> tuple[bool, list[str], list[str]]:
    """返回 (可用, blocked_reasons, required_actions)。"""
    blocked: list[str] = []
    actions: list[str] = []
    pk = promo['platform_key']
    key = promo_state_key(pk, promo['promotion_model'], promo['promotion_id'])
    state = user_states_map.get(key)
    subtotal = _effective_subtotal(user_state, list_price)

    if state and state.get('opted_out'):
        blocked.append('用户已取消使用')
        return False, blocked, actions

    if promo['effective_status'] == 'expired':
        blocked.append('活动已过期')
        return False, blocked, actions
    if promo['effective_status'] == 'upcoming':
        blocked.append('活动尚未开始')
        return False, blocked, actions

    if promo['is_member_only'] and not user_state.is_member.get(pk, False):
        blocked.append('需开通平台会员')
        actions.append(f'开通{platform_label_from_key(pk)}会员')
        return False, blocked, actions

    if promo['is_new_user_only'] and not user_state.is_new_user.get(pk, False):
        blocked.append('仅限新人用户')
        return False, blocked, actions

    if state and not state.get('eligible', True):
        reason = state.get('ineligible_reason') or '不满足使用条件'
        blocked.append(reason)
        return False, blocked, actions

    if state and state.get('used'):
        blocked.append('优惠券已使用')
        return False, blocked, actions

    if promo['is_claim_required']:
        claimed = state.get('claimed', False) if state else key in user_state.claimed_keys
        if not claimed:
            actions.append(f'领取「{promo["title"]}」')
            return False, blocked, actions

    threshold = promo.get('threshold_amount')
    if threshold is not None and subtotal < float(threshold):
        blocked.append(f'未满 ¥{threshold:.0f} 满减门槛')
        actions.append(f'凑单至 ¥{threshold:.0f}')
        return False, blocked, actions

    return True, blocked, actions


def load_user_states_map(device_id: str) -> dict:
    from compare.models import UserPromotionState

    if not device_id or device_id == 'guest':
        return {}
    out = {}
    for row in UserPromotionState.objects.filter(device_id=device_id):
        key = promo_state_key(row.platform_key, row.promotion_model, row.promotion_id)
        out[key] = {
            'claimed': row.claimed,
            'used': row.used,
            'eligible': row.eligible,
            'ineligible_reason': row.ineligible_reason,
            'opted_out': row.opted_out,
        }
    return out


def _promo_claimed(promo: dict, user_state: UserStateSummary, states_map: dict) -> bool:
    key = promo_state_key(
        promo['platform_key'], promo['promotion_model'], promo['promotion_id'],
    )
    state = states_map.get(key)
    if state:
        return bool(state.get('claimed'))
    return key in user_state.claimed_keys


def build_promotion_options(
    promos: list,
    user_state: UserStateSummary,
    states_map: dict,
    list_price: float,
) -> List[PromotionOption]:
    """全量优惠列表（含不可用原因与用户勾选状态）。"""
    options: list[PromotionOption] = []
    for promo in promos:
        key = promo_state_key(
            promo['platform_key'], promo['promotion_model'], promo['promotion_id'],
        )
        state = states_map.get(key)
        opted_out = bool(state.get('opted_out')) if state else False
        ok, blocked, actions = _user_promo_eligible(
            promo, user_state, states_map, list_price,
        )
        options.append(PromotionOption(
            promotion_key=key,
            promotion_id=int(promo['promotion_id']),
            promotion_model=promo['promotion_model'],
            title=promo['title'],
            discount_amount=float(promo['discount_amount'] or 0),
            threshold_amount=promo.get('threshold_amount'),
            is_stackable=bool(promo.get('is_stackable')),
            is_claim_required=bool(promo.get('is_claim_required')),
            effective_status=promo.get('effective_status') or 'active',
            claimed=_promo_claimed(promo, user_state, states_map),
            opted_out=opted_out,
            usable=ok,
            blocked_reason=blocked[0] if blocked else '',
            required_action=actions[0] if actions else '',
        ))
    return options


def _discount_from_applicable(applicable: list) -> tuple[float, list[str]]:
    if not applicable:
        return 0.0, []
    best = max(applicable, key=lambda p: p['discount_amount'])
    discount = best['discount_amount']
    titles = [best['title']]
    stackable = [
        p for p in applicable
        if p['is_stackable'] and p['promotion_id'] != best['promotion_id']
    ]
    if stackable:
        extra = max(stackable, key=lambda p: p['discount_amount'])
        discount += extra['discount_amount']
        titles.append(extra['title'])
    return discount, titles


def compute_offer_for_sku(
    *,
    platform_key: str,
    product_id: str,
    list_price: float,
    shop_name: str,
    spu_id: str,
    user_state: UserStateSummary,
    sku_pk: int | None = None,
    promotions: Optional[list] = None,
) -> dict:
    """单 SKU 优惠归并。"""
    pk = normalize_platform_key(platform_key)
    if promotions is not None:
        promos = [p for p in promotions if p['platform_key'] == pk]
    else:
        promos = fetch_promotions_for_product(spu_id, pk, sku_pk=sku_pk)
    states_map = load_user_states_map(user_state.device_id)

    promotion_options = build_promotion_options(
        promos, user_state, states_map, list_price,
    )

    applicable = []
    all_blocked: list[str] = []
    all_actions: list[str] = []

    for promo in promos:
        ok, blocked, actions = _user_promo_eligible(
            promo, user_state, states_map, list_price,
        )
        all_blocked.extend(blocked)
        all_actions.extend(actions)
        if ok:
            applicable.append(promo)

    all_active = [p for p in promos if p['effective_status'] == 'active']
    theoretical_discount, theo_titles = _discount_from_applicable(all_active)
    reachable_discount, reach_titles = _discount_from_applicable(applicable)

    coupon_price = (
        max(0.0, list_price - theoretical_discount) if theoretical_discount else list_price
    )
    if reachable_discount > 0:
        final_reachable = max(0.0, list_price - reachable_discount)
        reachable = True
    elif all_actions:
        final_reachable = round(coupon_price, 2)
        reachable = False
    else:
        final_reachable = round(list_price, 2)
        reachable = not promos or bool(applicable)

    seen_b, seen_a = set(), set()
    unique_blocked = []
    for b in all_blocked:
        if b not in seen_b:
            seen_b.add(b)
            unique_blocked.append(b)
    unique_actions = []
    for a in all_actions:
        if a not in seen_a:
            seen_a.add(a)
            unique_actions.append(a)

    return {
        'platform_key': pk,
        'platform_label': platform_label_from_key(pk),
        'product_id': product_id,
        'list_price': list_price,
        'coupon_price': round(coupon_price, 2),
        'final_reachable_price': round(final_reachable, 2),
        'reachable': reachable,
        'best_promotion_titles': (reach_titles or theo_titles)[:3],
        'blocked_reasons': unique_blocked[:3],
        'required_actions': unique_actions[:3],
        'shop_name': shop_name,
        'promotions': [o.to_dict() for o in promotion_options],
    }
