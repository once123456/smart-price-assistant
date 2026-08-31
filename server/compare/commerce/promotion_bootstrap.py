"""促销数据引导：recall 命中 SPU 无券时自动 seed，开发环境自动领券。"""
from __future__ import annotations

import logging
from typing import Iterable, List, Set

from django.conf import settings

from compare.commerce.unified_reader import fetch_promotions_for_spu
from compare.models import RecognitionTask, UserPromotionState

logger = logging.getLogger(__name__)


def _spu_ids_from_items(items: list) -> List[str]:
    out: Set[str] = set()
    for it in items or []:
        sid = (it.get('spuId') or it.get('spu_id') or '').strip()
        if sid:
            out.add(sid)
    return sorted(out)


def count_active_promotions_for_spu(spu_id: str) -> int:
    if not spu_id:
        return 0
    total = 0
    for promo in fetch_promotions_for_spu(spu_id):
        if promo.get('effective_status') == 'active':
            total += 1
    return total


def ensure_promotions_for_items(
    items: list,
    device_id: str = '',
    *,
    task_id: str = '',
) -> bool:
    """
    若 recall 命中 SPU 无 active 促销，则自动 seed（需库内有 ProductSKU）。
    返回是否执行了 seed。
    """
    if not getattr(settings, 'PROMOTION_AUTO_SEED', True):
        return False

    spu_ids = _spu_ids_from_items(items)
    if not spu_ids:
        return False

    missing = [sid for sid in spu_ids if count_active_promotions_for_spu(sid) == 0]
    if not missing:
        return False

    try:
        from compare.commerce.spu_promotion_seed import ensure_spu_promotions_for_ids

        dev = (device_id or '').strip() or 'test-device-detail'
        ensure_spu_promotions_for_ids(missing, [dev])
        logger.info(
            'auto-seeded SPU promotions for spu_ids=%s device=%s task=%s',
            missing[:5],
            dev,
            task_id,
        )
        return True
    except Exception as exc:
        logger.warning('promotion auto-seed failed: %s', exc)
        return False


def auto_claim_promotions_for_device(device_id: str, spu_ids: Iterable[str]) -> int:
    """开发环境：将需领券的 active 促销标记为已领取，使可达价生效。"""
    if not bool(getattr(settings, 'PROMOTION_AUTO_CLAIM', settings.DEBUG)):
        return 0
    if not device_id or device_id == 'guest':
        return 0

    claimed = 0
    for spu_id in spu_ids:
        if not spu_id:
            continue
        for promo in fetch_promotions_for_spu(spu_id):
            if promo.get('effective_status') != 'active':
                continue
            if not promo.get('is_claim_required'):
                continue
            lookup = {
                'device_id': device_id,
                'platform_key': promo['platform_key'],
                'promotion_model': promo['promotion_model'],
                'promotion_id': int(promo['promotion_id']),
            }
            row = UserPromotionState.objects.filter(**lookup).first()
            if row:
                if not row.claimed:
                    row.claimed = True
                    row.save(update_fields=['claimed'])
                    claimed += 1
                continue
            UserPromotionState.objects.create(
                **lookup,
                claimed=True,
                used=False,
                eligible=True,
                ineligible_reason='',
                opted_out=False,
            )
            claimed += 1
    if claimed:
        logger.info('auto-claimed %d promotions for device=%s', claimed, device_id)
    return claimed


def bootstrap_promotions_for_task(
    items: list,
    device_id: str = '',
    *,
    task_id: str = '',
) -> dict:
    """平台总结 / 购买方案共用：为 recall SPU 幂等写入各平台券，并开发环境自动领券。"""
    spu_ids = _spu_ids_from_items(items)
    if not spu_ids:
        return {'seeded': False, 'claimed': 0}
    seeded = False
    if getattr(settings, 'PROMOTION_AUTO_SEED', True):
        dev = (device_id or '').strip() or 'test-device-detail'
        from compare.commerce.spu_promotion_seed import ensure_spu_promotions_for_ids

        ensure_spu_promotions_for_ids(spu_ids, [dev])
        seeded = True
    claimed = auto_claim_promotions_for_device(device_id, spu_ids)
    return {'seeded': seeded, 'claimed': claimed}


def invalidate_platform_ai_for_task(task_id: str, device_id: str = '') -> None:
    from compare.recall.list_cache import invalidate_platform_ai_cache, platform_ai_cache_key

    task = RecognitionTask.objects.filter(task_id=task_id).first()
    task_version = (task.version if task else None) or 1
    cache_key = platform_ai_cache_key(
        task_id, task_version=task_version, device_id=device_id,
    )
    invalidate_platform_ai_cache(cache_key)


def clear_purchase_plan_cache(product_id: str, device_id: str = '') -> None:
    from compare.models import PurchasePlanCache

    dev = (device_id or '').strip() or 'guest'
    PurchasePlanCache.objects.filter(product_id=str(product_id), device_id=dev).delete()
