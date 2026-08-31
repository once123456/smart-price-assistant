"""首页 POST /personalized-rank：基于用户识物历史，非当前拍摄 task。"""
from compare.intake.mapper import build_search_key
from compare.providers.registry import get_alignment_scorer, get_home_personalizer
from compare.recall.engine import RecallHit
from compare.recall.mapper import spu_skus_to_product_items


def _normalize_history(body: dict) -> list:
    """从请求体解析历史记录列表（客户端 AsyncStorage 同步）。"""
    raw = body.get('history')
    if isinstance(raw, list) and raw:
        return raw
    last = body.get('lastAttributes') or body.get('attributes')
    if last:
        return [{'attributes': last}]
    return []


def _attrs_from_record(record: dict) -> dict:
    if not isinstance(record, dict):
        return {}
    attrs = record.get('attributes')
    if isinstance(attrs, dict):
        return attrs
    return record


def build_user_profile_from_history(history: list) -> dict:
    """
    聚合多条识物历史 → 用户兴趣画像（供召回与 Alignment query_item）。
    不使用当前 taskId / 拍摄会话。
    """
    records = [_attrs_from_record(h) for h in (history or []) if _attrs_from_record(h)]
    if not records:
        return {}

    brands = []
    categories = []
    colors = []
    for attrs in records:
        b = (attrs.get('brand') or '').strip()
        c = (attrs.get('categoryL2') or attrs.get('category') or '').strip()
        l1 = (attrs.get('categoryL1') or '').strip()
        col = (attrs.get('color') or '').strip()
        if b and b not in brands:
            brands.append(b)
        if c and c not in categories:
            categories.append(c)
        if l1 and l1 not in categories:
            categories.append(l1)
        if col and col not in colors:
            colors.append(col)

    primary = records[0]
    merged = dict(primary)
    if brands:
        merged['brand'] = brands[0]
    if categories:
        merged['categoryL2'] = categories[0]
        merged['category'] = categories[0]
    merged['_profile'] = {
        'brands': brands,
        'categories': categories,
        'colors': colors,
        'recordCount': len(records),
    }
    return merged


def build_query_item_from_history(history: list) -> dict:
    """用户历史画像 → query_item（Alignment 用，非单次拍摄图）。"""
    profile = dict(build_user_profile_from_history(history))
    if not profile:
        return {}
    profile_meta = profile.pop('_profile', None) or {}
    category = (
        profile.get('categoryL2')
        or profile.get('category')
        or '商品'
    )
    brands = profile_meta.get('brands') or []
    brand = brands[0] if brands else (profile.get('brand') or '')
    title_parts = []
    for b in brands[:2]:
        title_parts.append(b)
    for c in (profile_meta.get('categories') or [])[:2]:
        if c not in title_parts:
            title_parts.append(c)
    title = ' '.join(title_parts).strip() or build_search_key(profile)

    item_pvs = {
        k: v
        for k, v in profile.items()
        if v is not None and k not in ('confidence',)
    }
    return {
        'title': title,
        'category': str(category),
        'brand': str(brand),
        'itemPvs': item_pvs,
        'skuPvs': {
            'color': profile.get('color') or '',
            'storage': profile.get('storage') or profile.get('spec') or '',
            'spec': profile.get('spec') or '',
        },
        'image': '',
        'userProfile': profile_meta,
    }


def _interest_keywords(profile: dict) -> list[str]:
    """从历史画像提取召回关键词。"""
    meta = profile.get('_profile') or {}
    keys: list[str] = []
    for b in meta.get('brands') or []:
        if b and b not in keys:
            keys.append(b)
    for c in meta.get('categories') or []:
        if c and c not in keys:
            keys.append(c)
    for field in ('productTitle', 'categoryL3', 'categoryL2', 'categoryL1', 'brand'):
        val = (profile.get(field) or '').strip()
        if len(val) >= 2 and val not in keys:
            keys.append(val)
    if not keys and profile:
        for word in build_search_key(profile).split():
            if len(word) >= 2 and word not in keys:
                keys.append(word)
    return keys[:8]


def _recall_from_spu_catalog(keywords: list[str], limit: int) -> list:
    """从 ProductSPU/SKU 粗召回（与比价主链路一致）。"""
    from compare.recall.catalog_search import recall_spus_by_keywords

    hits = recall_spus_by_keywords(
        keywords, limit, recall_source='home_keyword',
    )
    return spu_skus_to_product_items(hits)[:limit]


def recall_candidates_for_history(history: list, limit: int = 50) -> list:
    """按历史兴趣关键词从 ProductSPU/SKU 召回候选商品。"""
    profile = build_user_profile_from_history(history)
    keywords = _interest_keywords(profile)
    return _recall_from_spu_catalog(keywords, limit)


def rank_for_home(
    items: list,
    *,
    query_item: dict = None,
    history: list = None,
    history_count: int = 0,
) -> list:
    if not items:
        return items
    profile = build_user_profile_from_history(history or [])
    ranker = get_home_personalizer()
    context = {
        'query_item': query_item or {},
        'attributes': profile,
        'history': history or [],
        'historyCount': history_count or len(history or []),
    }
    return ranker.rerank(items, context)


def home_personalizer_name() -> str:
    return get_home_personalizer().name


_REASON_BY_PERSONALIZER = {
    'rule_home': '根据你的识物历史偏好推荐',
    'alignment': '根据历史兴趣与商品对齐模型推荐',
    'http_home': '根据首页个性化推荐模型排序',
}


def fetch_personalized_rank(body: dict) -> dict:
    """
    首页个性化：仅基于用户识物历史（history / lastAttributes），
    不使用当前拍摄 taskId 或 task 召回。
    """
    history = _normalize_history(body)
    history_count = int(body.get('historyCount') or len(history))
    limit = max(1, min(50, int(body.get('limit') or 10)))

    based_on_history = bool(history)
    query_item = build_query_item_from_history(history) if history else {}
    items = recall_candidates_for_history(history, limit=limit * 3)
    ranked = rank_for_home(
        items,
        query_item=query_item,
        history=history,
        history_count=history_count,
    )[:limit]

    personalizer = home_personalizer_name()
    if based_on_history:
        subtitle = '根据你的识物历史'
        reason = _REASON_BY_PERSONALIZER.get(
            personalizer,
            '根据你的识物历史偏好推荐',
        )
    else:
        subtitle = '为你精选全网高性价比好物'
        reason = '热门好物推荐'

    return {
        'items': ranked,
        'title': '推荐榜单',
        'subtitle': subtitle,
        'reason': reason,
        'basedOnHistory': based_on_history,
        '_meta': {
            'homePersonalizer': personalizer,
            'alignmentProvider': get_alignment_scorer().name,
            'basedOnHistory': based_on_history,
            'historyCount': history_count,
        },
    }
