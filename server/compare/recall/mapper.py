"""SPU/SKU → 客户端 ProductItem / ProductListResponse。"""

from django.conf import settings
from django.db.models import Min

from compare.models import PriceSnapshot, ProductSKU, ProductSPU
from compare.commerce.synthetic import synthetic_offer_variants

SYNTHETIC_OFFER_COUNT = int(getattr(settings, 'SYNTHETIC_OFFER_COUNT', 3))

PLATFORM_LABEL_MAP: dict[str, str] = {
    'jd': '京东',
    'tmall': '天猫',
    'taobao': '淘宝',
    'pdd': '拼多多',
    'suning': '苏宁',
    'shopify': 'Shopify',
}


DOMESTIC_PLATFORM_KEYS = frozenset({'jd', 'tmall', 'taobao', 'pdd', 'suning'})

CN_SHOP_MARKERS = (
    '自营', '旗舰', '专营', '专卖店', '百亿', '官方正品',
    '京东', '天猫', '淘宝', '拼多多', '苏宁',
)


def is_domestic_shop_label(shop: str) -> bool:
    text = (shop or '').strip()
    if not text:
        return False
    return any(marker in text for marker in CN_SHOP_MARKERS)


def default_shop_for_platform(platform_key: str) -> str:
    return {
        'jd': '京东店铺',
        'tmall': '天猫店铺',
        'taobao': '淘宝店铺',
        'pdd': '拼多多店铺',
        'suning': '苏宁店铺',
        'shopify': '品牌直营',
    }.get(platform_key, '')


def resolve_shop_type(
    platform_key: str,
    shop_name: str | None,
    brand: str | None = None,
) -> str:
    """按平台规范化店铺展示名，避免 Shopify 等出现国内「xx专卖店」。"""
    key = normalize_platform_key(platform_key)
    shop = (shop_name or '').strip()

    if key in DOMESTIC_PLATFORM_KEYS:
        return shop or default_shop_for_platform(key)

    if shop and not is_domestic_shop_label(shop):
        return shop

    brand_clean = (brand or '').strip()
    if brand_clean:
        return f'{brand_clean} 官方店'

    return default_shop_for_platform(key)


def normalize_platform_key(raw: str | None) -> str:
    return (raw or 'shopify').strip().lower()


def platform_label_from_key(key: str) -> str:
    k = normalize_platform_key(key)
    return PLATFORM_LABEL_MAP.get(k, k)


def platform_key_from_item(item: dict) -> str:
    if item.get('platformKey'):
        return normalize_platform_key(str(item['platformKey']))
    label = (item.get('platform') or '').strip()
    for k, v in PLATFORM_LABEL_MAP.items():
        if v == label:
            return k
    return normalize_platform_key(label)


def normalize_goods_url(raw: str) -> str:
    url = (raw or '').strip()
    if not url or url == '0':
        return ''
    if url.startswith('//'):
        return 'https:' + url
    if url.startswith('http://') or url.startswith('https://'):
        return url
    return url


def _display_text(ch_val, en_val, default: str = '') -> str:
    """API 展示优先原文（英文/导入主字段），无原文时回退 _ch 译文。"""
    en = (en_val or '').strip()
    if en:
        return en
    return (ch_val or default).strip()


def resolve_spu_images(spu: ProductSPU) -> tuple:
    """返回 (imageUrl, imageUrls)。"""
    urls = []
    for u in (spu.image_urls or []):
        u = (u or '').strip()
        if not u:
            continue
        if u.startswith('//'):
            u = 'https:' + u
        urls.append(u)
    primary = (spu.image_url or '').strip()
    if primary:
        if primary.startswith('//'):
            primary = 'https:' + primary
        if not urls:
            urls = [primary]
        elif primary not in urls:
            urls = [primary] + urls
        return primary, urls
    return '', urls


def _sku_rating(sku: ProductSKU) -> float:
    good = int(sku.good_comment_count or 0)
    total = max(int(sku.comment_count or 0), 1)
    return round(min(5.0, (good / total) * 5), 1)


def _shop_tags(shop: str) -> list[str]:
    tags = []
    if '自营' in shop:
        tags.append('自营')
    if '旗舰' in shop or '官方' in shop:
        tags.append('官方正品')
    return tags


def _sku_to_offer_entry(sku: ProductSKU, brand: str = '') -> dict:
    price = float(sku.price or 0)
    platform_key = normalize_platform_key(sku.platform)
    return {
        'offerId': f'jd-{sku.pk}',
        'skuId': sku.pk,
        'shopName': resolve_shop_type(platform_key, sku.shop_name, brand),
        'price': price,
        'originalPrice': (
            round(float(sku.original_price), 2)
            if sku.original_price and sku.original_price > price
            else None
        ),
        'platform': (sku.platform or 'shopify').strip(),
        'url': normalize_goods_url(sku.goods_url),
        'isSynthetic': bool(sku.is_synthetic),
        'rating': _sku_rating(sku),
        'sales': int(sku.comment_count or 0),
    }


def _build_offers_for_hit(hit, primary_sku: ProductSKU) -> list[dict]:
    brand = (hit.spu.brand or '').strip()
    offers = [_sku_to_offer_entry(s, brand) for s in hit.skus]
    need = max(0, SYNTHETIC_OFFER_COUNT - len(offers))
    if need > 0:
        base = float(primary_sku.price or 0)
        platform_key = normalize_platform_key(primary_sku.platform)
        brand = (getattr(hit.spu, 'brand', None) or '').strip()
        for variant in synthetic_offer_variants(base, hit.spu.spu_id, need, platform_key, brand):
            offers.append({
                'offerId': f'synth-{hit.spu.spu_id}-{len(offers)}',
                'skuId': None,
                'shopName': variant['shop_name'],
                'price': variant['price'],
                'originalPrice': None,
                'platform': variant['platform'],
                'url': normalize_goods_url(primary_sku.goods_url),
                'isSynthetic': True,
                'rating': _sku_rating(primary_sku),
                'sales': int(primary_sku.comment_count or 0),
            })
    return offers


def spu_hit_to_product_item(
    hit,
    rank: int = 0,
    history_low_map: dict | None = None,
) -> dict | None:
    """RecallHit → ProductItem（主 id = 最低价 SKU）。"""
    spu: ProductSPU = hit.spu
    if not hit.skus:
        return None
    primary = min(hit.skus, key=lambda s: (float(s.price or 0), s.pk))
    price = float(primary.price or 0)
    good = int(primary.good_comment_count or 0)
    total = max(int(primary.comment_count or 0), 1)

    platform_key = normalize_platform_key(primary.platform)
    platform_label = platform_label_from_key(platform_key)
    shop = resolve_shop_type(platform_key, primary.shop_name, spu.brand)
    tags = _shop_tags(shop)
    if spu.is_secondhand:
        tags.append('二手')

    title = _display_text(spu.title_ch, spu.title, '未知商品')
    product_id = f'jd-{primary.pk}'
    image_url, image_urls = resolve_spu_images(spu)
    original = primary.original_price
    original_price = (
        round(float(original), 2) if original and original > price else None
    )

    hist = primary.history_low_price
    if hist is not None and hist > 0:
        history_low = float(hist)
    elif history_low_map and product_id in history_low_map:
        history_low = float(history_low_map[product_id])
    else:
        history_low = price

    return {
        'id': product_id,
        'spuId': spu.spu_id,
        'title': title,
        'name': title,
        'description': _display_text(spu.description_ch, spu.description),
        'categoryL1': _display_text(spu.category_l1_ch, spu.category_l1),
        'categoryL2': _display_text(spu.category_l2_ch, spu.category_l2),
        'categoryL3': _display_text(spu.category_l3_ch, spu.category_l3),
        'brand': (spu.brand or '').strip(),
        'isSecondhand': bool(spu.is_secondhand),
        'imageUrl': image_url,
        'imageUrls': image_urls,
        'price': price,
        'originalPrice': original_price,
        'platformKey': platform_key,
        'platform': platform_label,
        'shopType': shop,
        'tags': tags,
        'sales': total,
        'rating': _sku_rating(primary),
        'historyLowPrice': history_low,
        'rank': rank,
        'url': normalize_goods_url(primary.goods_url),
        'goodRate': round(good / total, 2),
        'commentCount': total,
        'recallScore': hit.recall_score,
        'recallSource': hit.recall_source,
        'offers': _build_offers_for_hit(hit, primary),
    }


def batch_history_low_prices_from_hits(hits: list) -> dict[str, float]:
    result: dict[str, float] = {}
    need_snap: list[str] = []
    for hit in hits:
        if not hit.skus:
            continue
        for sku in hit.skus:
            product_id = f'jd-{sku.pk}'
            price = float(sku.price or 0)
            hist = sku.history_low_price
            if hist is not None and hist > 0:
                result[product_id] = float(hist)
            else:
                need_snap.append(product_id)
                result[product_id] = price
    if need_snap:
        agg = (
            PriceSnapshot.objects.filter(product_id__in=need_snap)
            .values('product_id')
            .annotate(min_price=Min('price'))
        )
        for row in agg:
            pid = row['product_id']
            if pid and row['min_price'] is not None:
                result[pid] = float(row['min_price'])
    return result


def spu_skus_to_product_items(hits: list, start_rank: int = 1) -> list[dict]:
    history_low_map = batch_history_low_prices_from_hits(hits)
    items = []
    for i, hit in enumerate(hits):
        item = spu_hit_to_product_item(hit, start_rank + i, history_low_map)
        if item:
            items.append(item)
    return items


def sku_to_product_item(
    hit,
    sku: ProductSKU,
    rank: int = 0,
    history_low_map: dict | None = None,
) -> dict | None:
    """RecallHit + 单条 SKU → ProductItem（比价列表一行）。"""
    spu: ProductSPU = hit.spu
    price = float(sku.price or 0)
    good = int(sku.good_comment_count or 0)
    total = max(int(sku.comment_count or 0), 1)

    platform_key = normalize_platform_key(sku.platform)
    platform_label = platform_label_from_key(platform_key)
    shop = resolve_shop_type(platform_key, sku.shop_name, spu.brand)
    tags = _shop_tags(shop)
    if spu.is_secondhand:
        tags.append('二手')

    title = _display_text(spu.title_ch, spu.title, '未知商品')
    product_id = f'jd-{sku.pk}'
    image_url, image_urls = resolve_spu_images(spu)
    original = sku.original_price
    original_price = (
        round(float(original), 2) if original and original > price else None
    )

    hist = sku.history_low_price
    if hist is not None and hist > 0:
        history_low = float(hist)
    elif history_low_map and product_id in history_low_map:
        history_low = float(history_low_map[product_id])
    else:
        history_low = price

    return {
        'id': product_id,
        'spuId': spu.spu_id,
        'title': title,
        'name': title,
        'description': _display_text(spu.description_ch, spu.description),
        'categoryL1': _display_text(spu.category_l1_ch, spu.category_l1),
        'categoryL2': _display_text(spu.category_l2_ch, spu.category_l2),
        'categoryL3': _display_text(spu.category_l3_ch, spu.category_l3),
        'brand': (spu.brand or '').strip(),
        'isSecondhand': bool(spu.is_secondhand),
        'imageUrl': image_url,
        'imageUrls': image_urls,
        'price': price,
        'originalPrice': original_price,
        'platformKey': platform_key,
        'platform': platform_label,
        'shopType': shop,
        'tags': tags,
        'sales': total,
        'rating': _sku_rating(sku),
        'historyLowPrice': history_low,
        'rank': rank,
        'url': normalize_goods_url(sku.goods_url),
        'goodRate': round(good / total, 2),
        'commentCount': total,
        'recallScore': hit.recall_score,
        'recallSource': hit.recall_source,
    }


def spu_skus_to_flat_product_items(hits: list, start_rank: int = 1) -> list[dict]:
    """每个 SKU 一行 ProductItem（同 SPU 多平台比价）。"""
    history_low_map = batch_history_low_prices_from_hits(hits)
    items: list[dict] = []
    rank = start_rank
    for hit in hits:
        if not hit.skus:
            continue
        for sku in sorted(hit.skus, key=lambda s: (float(s.price or 0), s.pk)):
            item = sku_to_product_item(hit, sku, rank, history_low_map)
            if item:
                items.append(item)
                rank += 1
    return items


def calc_list_stats(items: list) -> dict:
    if not items:
        return {
            'minPrice': 0,
            'avgPrice': 0,
            'maxSpread': 0,
            'lowestPlatform': '京东',
            'summary': '暂未找到同类商品',
            'highlights': [],
            'summaryStatus': 'ready',
        }
    prices = [it['price'] for it in items]
    min_p = min(prices)
    max_p = max(prices)
    avg_p = round(sum(prices) / len(prices), 2)
    lowest = min(items, key=lambda x: x['price'])
    return {
        'minPrice': min_p,
        'avgPrice': avg_p,
        'maxSpread': round(max_p - min_p, 2),
        'lowestPlatform': lowest.get('platform') or '京东',
        'summary': (
            f'共找到 {len(items)} 件商品，最低价 ¥{min_p}，均价 ¥{avg_p}。'
        ),
        'highlights': [
            f'最低价 ¥{min_p}',
            f'均价 ¥{avg_p}',
        ],
        'summaryStatus': 'ready',
    }


def apply_filters(items: list, filters: dict) -> list:
    """列表筛选；实现见 compare.filters.product_filters.apply_product_filters。"""
    from compare.filters.product_filters import apply_product_filters

    return apply_product_filters(items, filters)


def _near_history_low_delta(item: dict) -> float:
    """与 client applySort('near_history_low') 一致：现价距历史低价的差值，越小越靠前。"""
    price = float(item.get('price') or 0)
    hist = item.get('historyLowPrice')
    if hist is None:
        hist = price
    return price - float(hist)


def sort_order_from_body(body: dict) -> str:
    """客户端 sortOrder：desc 大到小（默认），asc 从小到大。"""
    raw = (body.get('sortOrder') or body.get('sortDir') or 'desc')
    if isinstance(raw, str):
        raw = raw.strip().lower()
    else:
        raw = 'desc'
    if raw in ('asc', 'ascending', 'up', 'small_to_large'):
        return 'asc'
    return 'desc'


def apply_sort(items: list, sort_by: str, sort_order: str = 'desc') -> list:
    """非综合推荐排序；sort_order 与客户端 SortOrder 一致。"""
    desc = sort_order != 'asc'
    reverse = desc

    if sort_by in ('price_asc', 'price_desc', 'price'):
        return sorted(items, key=lambda x: x['price'], reverse=reverse)
    if sort_by == 'sales':
        return sorted(items, key=lambda x: x.get('sales') or 0, reverse=reverse)
    if sort_by == 'rating':
        return sorted(items, key=lambda x: x.get('rating') or 0, reverse=reverse)
    if sort_by == 'near_history_low':
        return sorted(items, key=_near_history_low_delta, reverse=reverse)
    # 兼容旧 sortBy
    if sort_by == 'good_rate':
        return sorted(
            items,
            key=lambda x: x.get('rating') or x.get('goodRate', 0),
            reverse=reverse,
        )
    if sort_by == 'comment_count':
        return sorted(
            items,
            key=lambda x: x.get('sales') or x.get('commentCount', 0),
            reverse=reverse,
        )
    return items


def apply_sort_order_to_list(items: list, sort_order: str) -> list:
    """综合推荐等已排好序的列表，按方向翻转。"""
    if sort_order == 'asc':
        return list(reversed(items))
    return items


def apply_card_action(items: list, card_id: str) -> list:
    if card_id == 'lowest_price':
        return sorted(items, key=lambda x: x['price'])[:50]
    if card_id == 'best_rating':
        return sorted(items, key=lambda x: x.get('rating') or 0, reverse=True)[:50]
    if card_id == 'hot_sales':
        return sorted(items, key=lambda x: x.get('sales') or 0, reverse=True)[:50]
    if card_id == 'official_only':
        return [
            it for it in items
            if '自营' in (it.get('shopType') or '') or '旗舰' in (it.get('shopType') or '')
        ]
    if card_id in ('compare_all', 'similar_style'):
        return items
    return items


def sort_key_from_client(sort: str) -> str:
    """客户端 SortType → 服务端 sort_by。"""
    return {
        'recommend': 'recommend',
        'price_asc': 'price_asc',
        'price_desc': 'price_desc',
        'rating': 'rating',
        'sales': 'sales',
        'near_history_low': 'near_history_low',
    }.get(sort or '', 'recommend')


def is_recommend_sort(sort_by: str, client_sort: str = '') -> bool:
    if client_sort == 'recommend':
        return True
    return sort_by in ('', 'recommend')


def card_id_from_body(body: dict) -> str:
    if body.get('cardId'):
        return str(body['cardId'])
    action = body.get('cardAction')
    if isinstance(action, dict) and action.get('type'):
        return str(action['type'])
    return ''
