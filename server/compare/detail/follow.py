"""降价关注 MyFollow CRUD + 预留价格检测钩子。"""

import re

from compare.detail.price_trend import fetch_price_trend
from compare.detail.product import get_product_sku
from compare.models import MyFollow, ProductSKU

SCOPE_SPU = MyFollow.SCOPE_SPU
SCOPE_SKU = MyFollow.SCOPE_SKU
SCOPE_SHOP = MyFollow.SCOPE_SHOP
VALID_SCOPES = {SCOPE_SPU, SCOPE_SKU, SCOPE_SHOP}
SKU_SENTINEL = MyFollow.SKU_SENTINEL
_PRODUCT_ID_LIKE_SPU = re.compile(r'^jd-\d+$', re.I)


class ShopScopeNotAvailable(Exception):
    """店铺级 scope 本期未开放。"""


def resolve_follow_keys(product_id: str) -> tuple[str, int | None]:
    """productId → (spu_id, sku_pk)。"""
    sku = get_product_sku(product_id)
    if sku:
        spu_id = sku.spu.spu_id if sku.spu_id else f'jd-{sku.pk}'
        return spu_id, sku.pk
    return '', None


def _price_and_spu_id(product_id: str) -> tuple[float, str]:
    sku = get_product_sku(product_id)
    if sku:
        spu_ext = sku.spu.spu_id if sku.spu_id else f'jd-{sku.pk}'
        return float(sku.price or 0), spu_ext
    return 0.0, ''


def _sku_id_for_db(scope: str, sku_id) -> int:
    if scope == SCOPE_SPU:
        return SKU_SENTINEL
    try:
        return int(sku_id or 0)
    except (TypeError, ValueError):
        return SKU_SENTINEL


def _sku_id_for_api(db_val: int, scope: str) -> int | None:
    if scope == SCOPE_SPU or db_val == SKU_SENTINEL:
        return None
    return db_val


def _canonicalize_follow_ids(
    spu_id: str,
    scope: str,
    sku_id,
    product_id: str,
) -> tuple[str, int | None]:
    """用 productId 校正客户端误传的 spuId（如将 jd-{pk} 当作 spuId）。"""
    product_id = (product_id or '').strip()
    spu_id = (spu_id or '').strip()
    resolved_spu = ''
    resolved_sku = None
    if product_id:
        resolved_spu, resolved_sku = resolve_follow_keys(product_id)

    if resolved_spu:
        if not spu_id or _PRODUCT_ID_LIKE_SPU.match(spu_id) or spu_id != resolved_spu:
            spu_id = resolved_spu
        if scope == SCOPE_SKU and sku_id is None:
            sku_id = resolved_sku
    elif not spu_id:
        raise ValueError('缺少 spuId')

    return spu_id, sku_id


def _normalize_scope(scope: str | None) -> str:
    value = (scope or SCOPE_SPU).strip().lower()
    if value not in VALID_SCOPES:
        raise ValueError('无效 scope')
    return value


def _validate_scope_params(
    scope: str,
    spu_id: str,
    sku_id=None,
    shop_name: str = '',
    platform: str = '',
) -> int:
    if scope == SCOPE_SHOP:
        raise ShopScopeNotAvailable('SHOP_SCOPE_NOT_AVAILABLE')
    if scope == SCOPE_SPU:
        return SKU_SENTINEL
    if scope == SCOPE_SKU:
        if sku_id is None:
            raise ValueError('scope=sku 时缺少 skuId')
        try:
            sku_pk = int(sku_id)
        except (TypeError, ValueError):
            raise ValueError('无效 skuId') from None
        sku = ProductSKU.objects.select_related('spu').filter(pk=sku_pk).first()
        if not sku:
            raise ValueError('skuId 不存在')
        actual_spu = sku.spu.spu_id if sku.spu_id else f'jd-{sku.pk}'
        if actual_spu != spu_id:
            raise ValueError('skuId 不属于该 spuId')
        return sku_pk
    return SKU_SENTINEL


def default_target_price(product_id: str = '') -> float | None:
    if product_id:
        trend = fetch_price_trend('', product_id)
        low = float(trend.get('lowestPrice') or 0)
        if low > 0:
            return round(low * 0.98)
        current, _ = _price_and_spu_id(product_id)
        if current > 0:
            return round(current * 0.98)
    return None


def _lookup_keys(
    device_id: str,
    spu_id: str,
    scope: str,
    sku_id=None,
    shop_name: str = '',
    platform: str = '',
) -> dict:
    return {
        'device_id': device_id.strip(),
        'spu_id': spu_id.strip(),
        'scope': scope,
        'sku_id': _sku_id_for_db(scope, sku_id),
        'shop_name': (shop_name or '').strip(),
        'platform': (platform or '').strip(),
    }


def _follow_to_dict(obj: MyFollow) -> dict:
    scope = obj.scope or SCOPE_SPU
    shop = (obj.shop_name or '').strip()
    plat = (obj.platform or '').strip()
    return {
        'id': obj.id,
        'deviceId': obj.device_id,
        'userId': obj.user_id or None,
        'spuId': obj.spu_id,
        'scope': scope,
        'skuId': _sku_id_for_api(obj.sku_id, scope),
        'shopName': shop or None,
        'platform': plat or None,
        'productId': (obj.product_id or '').strip() or None,
        'taskId': (obj.task_id or '').strip() or None,
        'title': (obj.title or '').strip() or None,
        'targetPrice': obj.target_price,
        'anchorPrice': obj.anchor_price,
        'isActive': obj.is_active,
        'createdAt': obj.created_at.isoformat() if obj.created_at else None,
        'updatedAt': obj.updated_at.isoformat() if obj.updated_at else None,
    }


def upsert_follow(
    device_id: str,
    spu_id: str = '',
    scope: str = SCOPE_SPU,
    sku_id=None,
    shop_name: str = '',
    platform: str = '',
    product_id: str = '',
    user_id: str = '',
    target_price=None,
    anchor_price=None,
    task_id: str = '',
    title: str = '',
) -> dict:
    if not device_id:
        raise ValueError('缺少 deviceId')

    scope = _normalize_scope(scope)
    product_id = (product_id or '').strip()
    spu_id, sku_id = _canonicalize_follow_ids(spu_id, scope, sku_id, product_id)

    sku_db = _validate_scope_params(scope, spu_id, sku_id, shop_name, platform)

    if anchor_price is None and product_id:
        anchor_price, _ = _price_and_spu_id(product_id)
    if anchor_price is None:
        anchor_price = 0.0

    if target_price is None and product_id:
        target_price = default_target_price(product_id)
    if target_price is not None:
        try:
            target_price = float(target_price)
        except (TypeError, ValueError) as exc:
            raise ValueError('无效 targetPrice') from exc
        if target_price <= 0:
            raise ValueError('targetPrice 须大于 0')

    keys = _lookup_keys(device_id, spu_id, scope, sku_db, shop_name, platform)
    existing = MyFollow.objects.filter(**keys).first()
    defaults = {
        'user_id': (user_id or '').strip(),
        'product_id': product_id,
        'task_id': (task_id or '').strip(),
        'title': (title or '').strip(),
        'target_price': target_price,
        'anchor_price': float(anchor_price or 0),
        'is_active': True,
    }
    if existing and target_price is not None:
        old_target = existing.target_price
        if old_target is None or abs(float(old_target) - float(target_price)) >= 0.005:
            defaults['alert_notified_at'] = None
            defaults['alert_notified_target'] = None
    obj, _created = MyFollow.objects.update_or_create(**keys, defaults=defaults)
    return _follow_to_dict(obj)


def remove_follow(
    device_id: str,
    spu_id: str = '',
    scope: str = SCOPE_SPU,
    sku_id=None,
    shop_name: str = '',
    platform: str = '',
    product_id: str = '',
) -> bool:
    if not device_id:
        raise ValueError('缺少 deviceId')

    scope = _normalize_scope(scope)
    product_id = (product_id or '').strip()
    spu_id, sku_id = _canonicalize_follow_ids(spu_id, scope, sku_id, product_id)

    keys = _lookup_keys(device_id, spu_id, scope, sku_id, shop_name, platform)
    updated = MyFollow.objects.filter(**keys, is_active=True).update(is_active=False)
    return updated > 0


def get_follow_status(
    device_id: str,
    spu_id: str = '',
    scope: str = SCOPE_SPU,
    sku_id=None,
    shop_name: str = '',
    platform: str = '',
    product_id: str = '',
) -> dict | None:
    if not device_id:
        raise ValueError('缺少 deviceId')

    scope = _normalize_scope(scope)
    product_id = (product_id or '').strip()
    spu_id, sku_id = _canonicalize_follow_ids(spu_id, scope, sku_id, product_id)

    keys = _lookup_keys(device_id, spu_id, scope, sku_id, shop_name, platform)
    obj = MyFollow.objects.filter(**keys, is_active=True).first()
    if not obj:
        return None
    return _follow_to_dict(obj)


def list_follows(device_id: str, scope: str | None = None) -> list[dict]:
    if not device_id:
        raise ValueError('缺少 deviceId')
    qs = MyFollow.objects.filter(device_id=device_id.strip(), is_active=True)
    if scope:
        qs = qs.filter(scope=_normalize_scope(scope))
    return [_follow_to_dict(obj) for obj in qs.order_by('-created_at')]


def add_follow(
    device_id: str,
    product_id: str,
    user_id: str = '',
    target_price=None,
    task_id: str = '',
    **kwargs,
) -> dict:
    """兼容旧调用：按 productId 创建 scope=sku 订阅。"""
    spu_id, sku_pk = resolve_follow_keys(product_id)
    if not spu_id:
        raise ValueError('无法解析 spuId')
    return upsert_follow(
        device_id=device_id,
        spu_id=spu_id,
        scope=SCOPE_SKU,
        sku_id=sku_pk,
        product_id=product_id,
        user_id=user_id,
        target_price=target_price,
        task_id=task_id,
        **kwargs,
    )


def is_following(device_id: str, product_id: str) -> bool:
    """兼容旧调用：按 productId 查询 scope=sku 订阅。"""
    spu_id, sku_pk = resolve_follow_keys(product_id)
    if not spu_id:
        return False
    return get_follow_status(
        device_id,
        spu_id=spu_id,
        scope=SCOPE_SKU,
        sku_id=sku_pk,
    ) is not None


def check_price_alerts() -> int:
    """全设备扫描降价命中数（客户端检查走 follow_monitor.check_alerts_for_device）。"""
    from compare.detail.follow_monitor import check_price_alerts_all_devices

    return check_price_alerts_all_devices()
