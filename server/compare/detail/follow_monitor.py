"""降价提醒监控：按 scope 取现价并与 target_price 比对。"""
from __future__ import annotations

from typing import TYPE_CHECKING

from django.db.models import Min
from django.utils import timezone

from compare.detail.follow import SCOPE_SHOP, SCOPE_SKU, SCOPE_SPU, SKU_SENTINEL
from compare.detail.product import parse_product_pk
from compare.models import MyFollow, ProductSKU

if TYPE_CHECKING:
    pass


def _sku_pk_for_follow(row: MyFollow) -> int | None:
    if row.sku_id and row.sku_id != SKU_SENTINEL:
        return int(row.sku_id)
    product_id = (row.product_id or '').strip()
    if product_id:
        return parse_product_pk(product_id)
    return None


def current_price_for_follow(row: MyFollow) -> float | None:
    """按 scope 返回当前可比价；无数据时返回 None。"""
    scope = row.scope or SCOPE_SPU

    if scope == SCOPE_SHOP:
        return None

    if scope == SCOPE_SKU:
        pk = _sku_pk_for_follow(row)
        if pk is None:
            return None
        sku = ProductSKU.objects.filter(pk=pk).first()
        if not sku or sku.price is None:
            return None
        return float(sku.price)

    spu_id = (row.spu_id or '').strip()
    if not spu_id:
        return None
    agg = (
        ProductSKU.objects.filter(spu__spu_id=spu_id, price__isnull=False)
        .aggregate(min_price=Min('price'))
    )
    min_price = agg.get('min_price')
    if min_price is None:
        return None
    return float(min_price)


def _already_notified_for_target(row: MyFollow, target: float) -> bool:
    if row.alert_notified_at is None or row.alert_notified_target is None:
        return False
    return abs(float(row.alert_notified_target) - target) < 0.005


def _follow_hit_to_dict(row: MyFollow, current_price: float, target: float) -> dict:
    return {
        'followId': row.id,
        'title': (row.title or '').strip() or None,
        'productId': (row.product_id or '').strip() or None,
        'taskId': (row.task_id or '').strip() or None,
        'spuId': row.spu_id,
        'scope': row.scope or SCOPE_SPU,
        'targetPrice': round(target, 2),
        'currentPrice': round(current_price, 2),
    }


def check_alerts_for_device(device_id: str, *, persist: bool = True) -> dict:
    """
    扫描设备下有效订阅，返回命中列表。
    persist=True 时写入 alert_notified_* 防止同目标价重复提醒。
    """
    if not (device_id or '').strip():
        raise ValueError('缺少 deviceId')

    device_id = device_id.strip()
    rows = list(
        MyFollow.objects.filter(device_id=device_id, is_active=True).order_by('id'),
    )
    triggered: list[dict] = []
    now = timezone.now()

    for row in rows:
        target = row.target_price
        if target is None or float(target) <= 0:
            continue
        target_f = float(target)

        current = current_price_for_follow(row)
        if current is None or current <= 0:
            continue
        if current > target_f + 0.004:
            continue
        if _already_notified_for_target(row, target_f):
            continue

        triggered.append(_follow_hit_to_dict(row, current, target_f))
        if persist:
            row.alert_notified_at = now
            row.alert_notified_target = target_f
            row.save(update_fields=['alert_notified_at', 'alert_notified_target', 'updated_at'])

    return {'checked': len(rows), 'triggered': triggered}


def check_price_alerts_all_devices() -> int:
    """全库扫描（供 management command / 将来 cron）。"""
    device_ids = (
        MyFollow.objects.filter(is_active=True)
        .values_list('device_id', flat=True)
        .distinct()
    )
    total = 0
    for device_id in device_ids:
        if not device_id:
            continue
        result = check_alerts_for_device(device_id, persist=True)
        total += len(result.get('triggered') or [])
    return total
