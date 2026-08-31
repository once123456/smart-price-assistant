"""按 productId（jd-{sku_pk}）查询 ProductSKU 并映射为 ProductItem。"""

import re

from compare.models import ProductSKU
from compare.recall.engine import RecallHit
from compare.recall.mapper import spu_hit_to_product_item


_PRODUCT_ID_RE = re.compile(r'^jd-(\d+)$', re.I)


def parse_product_pk(product_id: str):
    if not product_id:
        return None
    m = _PRODUCT_ID_RE.match(str(product_id).strip())
    if not m:
        return None
    try:
        return int(m.group(1))
    except (TypeError, ValueError):
        return None


def get_product_sku(product_id: str):
    pk = parse_product_pk(product_id)
    if pk is None:
        return None
    return ProductSKU.objects.select_related('spu').filter(pk=pk).first()


def get_product_item(product_id: str) -> dict | None:
    sku = get_product_sku(product_id)
    if not sku:
        return None
    hit = RecallHit(
        spu=sku.spu,
        skus=[sku],
        recall_score=None,
        recall_source='detail',
    )
    return spu_hit_to_product_item(hit)


def resolve_detail_product_item(
    task_id: str = '',
    product_id: str = '',
) -> dict | None:
    """
    详情域单条商品查询：ProductSKU + SPU，不经过列表召回/重排/缓存。
    task_id 保留供后续按 task 扩展；当前仅使用 product_id。
    """
    _ = task_id
    if not product_id:
        return None
    return get_product_item(product_id)
