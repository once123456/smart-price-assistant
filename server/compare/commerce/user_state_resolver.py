"""用户优惠状态解析器。"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from compare.commerce.schemas import TimeContext, UserStateSummary, promo_state_key
from compare.models import UserPromotionState

DEFAULT_PLATFORMS = ('jd', 'taobao', 'tmall', 'pdd', 'shopify')

# 测试设备默认画像
TEST_DEVICE_PROFILES = {
    'test-device-detail': {
        'is_member': {'jd': True, 'taobao': False, 'tmall': True, 'pdd': False, 'shopify': True},
        'is_new_user': {'jd': False, 'taobao': True, 'tmall': False, 'pdd': False, 'shopify': True},
        'cart_subtotal': 280.0,
    },
}


def build_time_context(now: Optional[datetime] = None) -> TimeContext:
    from django.utils import timezone

    ts = now or timezone.now()
    return TimeContext(now_iso=ts.isoformat())


def resolve_user_state(
    device_id: str = '',
    user_id: str = '',
    cart_subtotal: Optional[float] = None,
) -> UserStateSummary:
    profile = TEST_DEVICE_PROFILES.get(device_id, {})
    is_member = {p: profile.get('is_member', {}).get(p, False) for p in DEFAULT_PLATFORMS}
    is_new_user = {p: profile.get('is_new_user', {}).get(p, True) for p in DEFAULT_PLATFORMS}
    subtotal = cart_subtotal if cart_subtotal is not None else profile.get('cart_subtotal', 0.0)

    claimed_keys: list[str] = []
    used_keys: list[str] = []

    if device_id:
        for row in UserPromotionState.objects.filter(device_id=device_id):
            key = promo_state_key(row.platform_key, row.promotion_model, row.promotion_id)
            if row.claimed:
                claimed_keys.append(key)
            if row.used:
                used_keys.append(key)

    return UserStateSummary(
        device_id=device_id or 'guest',
        is_member=is_member,
        is_new_user=is_new_user,
        claimed_keys=claimed_keys,
        used_keys=used_keys,
        cart_subtotal=float(subtotal or 0),
    )
