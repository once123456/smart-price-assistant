"""商品详情域：价格走势、购买方案、降价关注。"""

from compare.detail.follow import (
    add_follow,
    get_follow_status,
    is_following,
    list_follows,
    remove_follow,
    upsert_follow,
)
from compare.detail.price_trend import fetch_price_trend
from compare.detail.product import (
    get_product_item,
    parse_product_pk,
    resolve_detail_product_item,
)
from compare.detail.purchase_plan import fetch_purchase_plans

__all__ = [
    'fetch_price_trend',
    'fetch_purchase_plans',
    'get_product_item',
    'resolve_detail_product_item',
    'parse_product_pk',
    'add_follow',
    'upsert_follow',
    'remove_follow',
    'get_follow_status',
    'list_follows',
    'is_following',
]
