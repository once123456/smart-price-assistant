"""ProductItem / query_item ↔ rec RerankRequest / blocks 扁平化。"""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from compare.filters.product_filters import (
    client_filters_to_rec,
    extract_adapter_meta,
    merge_filter_keywords_into_structured,
    merge_query_item_into_structured,
    merge_supplement_into_structured,
    supplement_to_rec_preferences,
)
from compare.orchestration.effective_query import build_effective_query

__all__ = [
    'apply_flat_order',
    'build_rerank_request',
    'build_structured_attrs',
    'client_filters_to_rec',
    'flatten_block_candidate_ids',
    'flatten_rerank_response',
    'product_item_to_candidate',
]


def _first(*values: Any) -> str:
    for v in values:
        if v is None:
            continue
        text = str(v).strip()
        if text:
            return text
    return ''


def build_structured_attrs(query_item: Optional[dict], attributes: Optional[dict]) -> dict:
    qi = query_item or {}
    attrs = dict(attributes or {})
    sku = qi.get('skuPvs') if isinstance(qi.get('skuPvs'), dict) else {}
    item_pvs = qi.get('itemPvs') if isinstance(qi.get('itemPvs'), dict) else {}

    brand = _first(attrs.get('brand'), qi.get('brand'), item_pvs.get('brand'))
    model = _first(attrs.get('model'), item_pvs.get('model'))
    storage = _first(
        attrs.get('storage'),
        sku.get('storage'),
        attrs.get('spec'),
        sku.get('spec'),
    )
    color = _first(attrs.get('color'), sku.get('color'))
    category = _first(
        attrs.get('categoryL2'),
        attrs.get('category'),
        qi.get('categoryL2'),
        qi.get('category'),
        '商品',
    )
    spec = _first(attrs.get('spec'), sku.get('spec'))
    condition = '二手' if attrs.get('isSecondhand') else _first(attrs.get('condition'), '全新')

    structured: Dict[str, Any] = {
        'brand': brand or None,
        'model': model or None,
        'storage': storage or None,
        'color': color or None,
        'spec': spec or None,
        'category': category,
        'condition': condition,
    }
    return {k: v for k, v in structured.items() if v is not None}


def _sku_id_from_product_id(product_id: str) -> str | None:
    pid = str(product_id or '').strip()
    if pid.startswith('jd-'):
        return pid[3:] or None
    return None


def product_item_to_candidate(item: dict, index: int) -> dict:
    product_id = str(item.get('id') or f'item_{index}')
    title = _first(item.get('title'), item.get('name'), '未知商品')
    price = float(item.get('price') or 0)
    tags = item.get('tags') or []
    shop = (item.get('shopType') or item.get('platform') or '').strip()
    is_self = '自营' in shop or '自营' in tags
    is_official = '旗舰' in shop or '官方' in shop

    attrs: Dict[str, Any] = {}
    if item.get('categoryL3'):
        attrs['version'] = str(item['categoryL3'])
    if item.get('isSecondhand'):
        attrs['condition'] = '二手'
        attrs['condition_norm'] = 'used'

    def _map_offer(offer_raw: dict, idx: int) -> dict:
        o_price = float(offer_raw.get('price') or price)
        o_shop = (offer_raw.get('shopName') or shop or '京东').strip()
        o_url = offer_raw.get('url') or item.get('url')
        o_id = offer_raw.get('offerId') or f'{product_id}_offer_{idx}'
        o_platform = (offer_raw.get('platform') or 'jd').strip()
        if o_platform == 'shopify':
            o_platform = 'jd'
        return {
            'offer_id': str(o_id),
            'platform': o_platform,
            'seller_name': o_shop,
            'price': o_price,
            'coupon_price': o_price,
            'final_price': o_price,
            'stock_status': 'in_stock',
            'url': o_url,
        }

    raw_offers = item.get('offers')
    if isinstance(raw_offers, list) and raw_offers:
        offers = [_map_offer(o, i) for i, o in enumerate(raw_offers) if isinstance(o, dict)]
    else:
        offers = [_map_offer({}, 0)]

    quality = {
        'rating': item.get('rating'),
        'review_count': item.get('commentCount') or item.get('sales'),
        'sales': item.get('sales'),
        'is_self_operated': is_self,
        'is_official_store': is_official,
    }

    return {
        'candidate_id': product_id,
        'product_id': product_id,
        'sku_id': _sku_id_from_product_id(product_id),
        'spu_id': item.get('spuId') or item.get('spu_id'),
        'title': title,
        'brand': _first(item.get('brand')),
        'category': _first(item.get('categoryL2'), item.get('categoryL3'), '商品'),
        'main_image_url': item.get('imageUrl'),
        'product_url': item.get('url'),
        'attrs': attrs,
        'image_similarity': item.get('imageSimilarity'),
        'recall_score': item.get('recallScore') or item.get('goodRate'),
        'recall_source': item.get('recallSource') or 'unknown',
        'offers': offers,
        'quality': quality,
    }


def build_rerank_request(
    items: List[dict],
    *,
    query_item: Optional[dict] = None,
    attributes: Optional[dict] = None,
    filters: Optional[dict] = None,
    supplement_json: Optional[dict] = None,
    task_id: str = '',
    top_k: int = 30,
    debug: bool = False,
) -> dict:
    effective = build_effective_query(query_item, attributes, supplement_json)
    eff_qi = effective['query_item']
    eff_attrs = effective['attributes']
    anchor_category = effective.get('anchor_category')

    structured = merge_supplement_into_structured(
        merge_query_item_into_structured(
            merge_filter_keywords_into_structured(
                build_structured_attrs(eff_qi, eff_attrs),
                filters,
            ),
            eff_qi,
        ),
        supplement_json,
    )
    if anchor_category:
        structured['category'] = anchor_category

    rec_filters = client_filters_to_rec(filters)
    rec_preferences = supplement_to_rec_preferences(supplement_json)
    adapter_meta = extract_adapter_meta(filters)

    query_id = task_id or str(uuid.uuid4())

    # 不设 ocr_text/raw_text：列表 NL 已在客户端 filters 解析，避免 QueryFilterParser 污染
    query: Dict[str, Any] = {
        'query_id': query_id,
        'structured_attrs': structured,
        'query_category': anchor_category or structured.get('category'),
        'filters': rec_filters,
    }
    if rec_preferences:
        query['preferences'] = rec_preferences

    return {
        'request_id': f'rrk_{query_id}',
        'query': query,
        'candidates': [
            product_item_to_candidate(it, i) for i, it in enumerate(items)
        ],
        'controls': {
            'top_k': top_k,
            'enable_dedup': True,
            'dedup_spu_id': False,
            'max_per_platform': 10,
            'enable_risk_filter': True,
            'enable_alternative_block': True,
            'debug': debug,
        },
        '_adapter_meta': adapter_meta,
    }


def flatten_block_candidate_ids(blocks: dict) -> List[str]:
    ids: List[str] = []
    seen: set = set()

    def add(cid: Any) -> None:
        if not cid:
            return
        key = str(cid)
        if key in seen:
            return
        seen.add(key)
        ids.append(key)

    cluster = blocks.get('exact_match_cluster')
    if isinstance(cluster, dict):
        add(cluster.get('candidate_id'))

    for offer in blocks.get('price_compare_offers') or []:
        if isinstance(offer, dict):
            add(offer.get('candidate_id'))

    for card in blocks.get('similar_products') or []:
        if isinstance(card, dict):
            add(card.get('candidate_id'))

    for card in blocks.get('alternatives') or []:
        if isinstance(card, dict):
            add(card.get('candidate_id'))

    return ids


def flatten_rerank_response(response: dict) -> List[str]:
    debug = response.get('debug_info')
    if isinstance(debug, dict):
        traces = debug.get('candidate_traces') or []
        ranked = [
            t
            for t in traces
            if isinstance(t, dict)
            and not t.get('filtered')
            and t.get('rank_after_constraints') is not None
        ]
        if ranked:
            ranked.sort(key=lambda t: int(t['rank_after_constraints']))
            ids = [str(t['candidate_id']) for t in ranked if t.get('candidate_id')]
            if ids:
                return ids

    blocks = response.get('blocks')
    if isinstance(blocks, dict):
        return flatten_block_candidate_ids(blocks)
    return []


def apply_flat_order(items: List[dict], ordered_ids: List[str]) -> List[dict]:
    by_id = {str(it.get('id')): it for it in items if it.get('id')}
    out: List[dict] = []
    seen: set = set()
    for cid in ordered_ids:
        it = by_id.get(cid)
        if it is None or cid in seen:
            continue
        seen.add(cid)
        out.append(it)
    for it in items:
        cid = str(it.get('id') or '')
        if cid and cid not in seen:
            out.append(it)
    return out
