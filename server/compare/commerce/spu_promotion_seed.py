"""仅为指定 SPU 写入各平台 SPU 级通用券（轻量 seed，不跑全量 87 条）。"""
from __future__ import annotations

import logging
from typing import Iterable, List

from django.utils import timezone

from compare.management.commands.seed_promotions import _seed_spu_universal_coupon
from compare.models import PLATFORM_PROMOTION_MODELS, PLATFORM_PROMOTION_TABLES

logger = logging.getLogger(__name__)


def ensure_spu_promotions_for_ids(
    spu_ids: Iterable[str],
    device_ids: List[str],
) -> int:
    """为每个 SPU × 平台写入/更新 SPU 级通用券，返回写入平台券数量。"""
    ids = [s.strip() for s in spu_ids if s and str(s).strip()]
    if not ids or not device_ids:
        return 0

    now = timezone.now()
    written = 0
    created_promos: list = []
    for spu_id in ids:
        for platform_key, model in PLATFORM_PROMOTION_MODELS.items():
            table = PLATFORM_PROMOTION_TABLES[platform_key]
            _seed_spu_universal_coupon(
                spu_id,
                platform_key,
                model,
                table,
                now,
                device_ids,
                created_promos,
            )
            written += 1
    if written:
        logger.info(
            'ensured SPU promotions spu_count=%d platform_writes=%d devices=%s',
            len(ids),
            written,
            device_ids[:2],
        )
    return written
