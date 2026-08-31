"""自然语言解析（规则 fallback），支持硬筛 / 软偏好分层与多标签拆分。"""
import re
from typing import Any, List, Optional

from compare.llm.nl_query.session import (
    merge_tags_round,
    new_tag_id,
    rebuild_state_from_tags,
    split_hard_filter_tags,
    _SOFT_PREF_LABELS,
    _SORT_LABELS,
)


def _detect_soft_preferences(q: str) -> list[dict]:
    """每个软偏好独立一个 tag。"""
    tags: list[dict] = []
    checks = [
        ('gift', 0.8, ['送礼', '礼物'], 'gift'),
        ('value_for_money', 0.7, ['性价比', '实惠'], 'value_for_money'),
        ('lightweight', 0.7, ['轻薄', '便携', '轻一点'], 'lightweight'),
        ('camera_focus', 0.75, ['拍照', '影像', '相机'], 'camera_focus'),
    ]
    for pref_key, weight, keywords, rule_tag in checks:
        if any(kw in q for kw in keywords):
            tags.append({
                'id': new_tag_id(),
                'label': _SOFT_PREF_LABELS.get(pref_key, pref_key),
                'type': 'soft_preference',
                'payload': {
                    'preferences': {pref_key: weight},
                    'recallExpansion': {'ruleTags': [rule_tag]},
                },
            })
    return tags


def _parse_filters(q: str) -> dict:
    filters: dict = {}
    m = re.search(r'(\d+)\s*[-~到至]\s*(\d+)', q)
    if m:
        filters['minPrice'] = float(m.group(1))
        filters['maxPrice'] = float(m.group(2))
    else:
        m_yuan = re.search(r'(\d+)\s*元', q)
        if m_yuan:
            filters['maxPrice'] = float(m_yuan.group(1))
        if '以内' in q and filters.get('maxPrice') is None:
            m_inner = re.search(r'(\d+)', q)
            if m_inner:
                filters['maxPrice'] = float(m_inner.group(1))
        m2 = re.search(r'低于\s*(\d+)', q)
        if m2:
            filters['maxPrice'] = float(m2.group(1))
        m3 = re.search(r'高于\s*(\d+)', q)
        if m3:
            filters['minPrice'] = float(m3.group(1))
        m_below = re.search(r'(\d+)\s*以下', q)
        if m_below and filters.get('maxPrice') is None:
            filters['maxPrice'] = float(m_below.group(1))

    if '自营' in q:
        filters['shop'] = '自营'
    if '白色' in q:
        filters['color'] = '白色'
    if '黑色' in q:
        filters['color'] = '黑色'

    storage_m = re.search(r'(\d+)\s*[Gg]', q)
    if storage_m:
        filters['storage'] = f"{storage_m.group(1)}G"

    rating_match = re.search(r'([\d.]+)\s*分', q)
    if rating_match:
        filters['minRating'] = float(rating_match.group(1))

    q_lower = q.lower()
    if '女生' in q or '女款' in q or (q_lower == '女'):
        filters['keyword'] = '女'
    elif '男生' in q or '男款' in q or (q_lower == '男'):
        filters['keyword'] = '男'

    if '杂牌' in q or '不要杂牌' in q:
        filters['excludeBrands'] = ['杂牌', '无品牌']
    if '平价' in q or '学生' in q:
        filters.setdefault('maxPrice', 200.0)

    return filters


def _parse_sort(q: str) -> tuple[str, Optional[dict]]:
    if '便宜' in q or '低价' in q or '最低' in q:
        return 'price_asc', {
            'id': new_tag_id(),
            'label': _SORT_LABELS['price_asc'],
            'type': 'sort_only',
            'payload': {'sortBy': 'price_asc'},
        }
    if '贵' in q or '高价' in q:
        return 'price_desc', {
            'id': new_tag_id(),
            'label': _SORT_LABELS['price_desc'],
            'type': 'sort_only',
            'payload': {'sortBy': 'price_desc'},
        }
    if '好评' in q or '口碑' in q:
        return 'good_rate', {
            'id': new_tag_id(),
            'label': _SORT_LABELS['good_rate'],
            'type': 'sort_only',
            'payload': {'sortBy': 'good_rate'},
        }
    return '', None


def _resolve_intent(round_tags: list, sort_by: str) -> str:
    types = {t.get('type') for t in round_tags if t.get('type')}
    if sort_by and len(types) <= 1 and types <= {'sort_only'}:
        return 'sort_only'
    if len(types) > 1:
        return 'mixed'
    if types:
        return next(iter(types))
    return 'hard_filter'


def parse_nl_filter(
    query: str,
    existing_tags: Optional[list] = None,
    existing_supplement: Optional[dict] = None,
) -> dict:
    q = query.strip()
    del existing_supplement  # 状态由 tags 重建

    sort_by, sort_tag = _parse_sort(q)
    filters = _parse_filters(q)
    round_tags: List[dict] = []

    round_tags.extend(split_hard_filter_tags(filters))
    round_tags.extend(_detect_soft_preferences(q))
    if sort_tag:
        round_tags.append(sort_tag)

    all_tags = merge_tags_round(existing_tags or [], round_tags)
    rebuilt = rebuild_state_from_tags(all_tags)
    intent = _resolve_intent(round_tags, sort_by)
    tag = round_tags[-1] if round_tags else None

    return {
        'filters': rebuilt.get('filters') or {},
        'sortBy': sort_by,
        'interpretation': q,
        'intent': intent,
        'tag': tag,
        'tags': all_tags,
        'supplementJson': rebuilt.get('supplementJson') or {},
        'preferences': rebuilt.get('preferences') or {},
        'recallExpansion': rebuilt.get('recallExpansion') or {},
        'triggerRecall': rebuilt.get('triggerRecall', False),
    }
