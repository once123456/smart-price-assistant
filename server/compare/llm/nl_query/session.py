"""NL 会话：标签累积、合并 filters / supplement。"""
from __future__ import annotations

import uuid
from copy import deepcopy
from typing import Any, Dict, List, Optional

from compare.models import RecognitionTask


def new_tag_id() -> str:
    return f't_{uuid.uuid4().hex[:8]}'


# hard_filter 中互斥的 payload key（同 key 新标签替换旧标签）
_HARD_FILTER_EXCLUSIVE_KEYS = frozenset({
    'maxPrice', 'minPrice', 'color', 'brand', 'storage', 'minRating',
    'keyword', 'shop', 'excludeBrands', 'platformInclude',
})

_SOFT_PREF_LABELS = {
    'gift': '适合送礼',
    'value_for_money': '性价比高',
    'lightweight': '轻薄',
    'camera_focus': '拍照好',
    'self_operated': '自营优先',
}

_SORT_LABELS = {
    'price_asc': '价格从低到高',
    'price_desc': '价格从高到低',
    'good_rate': '好评优先',
    'sales': '销量优先',
    'recommend': '综合推荐',
}


def _hard_filter_conflicts(tag: dict, new_tag: dict) -> bool:
    if tag.get('type') != 'hard_filter' or new_tag.get('type') != 'hard_filter':
        return False
    old_keys = set((tag.get('payload') or {}).keys())
    new_keys = set((new_tag.get('payload') or {}).keys())
    return bool(old_keys & new_keys & _HARD_FILTER_EXCLUSIVE_KEYS)


def merge_tags(existing: List[dict], new_tag: dict) -> List[dict]:
    tags = list(existing or [])
    if not new_tag:
        return tags
    tid = new_tag.get('id')
    if tid:
        tags = [t for t in tags if t.get('id') != tid]
    if new_tag.get('type') == 'hard_filter':
        tags = [t for t in tags if not _hard_filter_conflicts(t, new_tag)]
    tags.append(new_tag)
    return tags


def merge_tags_round(existing: List[dict], new_tags: List[dict]) -> List[dict]:
    out = list(existing or [])
    for tag in new_tags or []:
        out = merge_tags(out, tag)
    return out


def hard_filter_label_for_key(key: str, value: Any) -> str:
    if key == 'maxPrice':
        return f'{int(value)}元以下'
    if key == 'minPrice':
        return f'{int(value)}元以上'
    if key == 'shop':
        return str(value)
    if key == 'excludeBrands':
        return '排除杂牌'
    if key == 'minRating':
        return f'{value}分以上'
    if key == 'platformInclude':
        return '指定平台'
    return str(value)


def split_hard_filter_tags(filters: dict) -> List[dict]:
    """将 filters dict 拆为多个 hard_filter 标签（每维度一个）。"""
    tags: List[dict] = []
    for key, value in (filters or {}).items():
        if value is None:
            continue
        if key == 'excludeBrands' and not value:
            continue
        label = hard_filter_label_for_key(key, value)
        tags.append({
            'id': new_tag_id(),
            'label': label,
            'type': 'hard_filter',
            'payload': {key: value},
        })
    return tags


def rebuild_state_from_tags(tags: List[dict]) -> dict:
    """从标签列表重建 filters / supplement / preferences。"""
    filters: Dict[str, Any] = {}
    supplement: Dict[str, Any] = {}
    preferences: Dict[str, float] = {}
    recall_expansion: Dict[str, Any] = {}
    trigger_recall = False

    for tag in tags or []:
        ttype = tag.get('type') or ''
        payload = tag.get('payload') or {}
        if ttype == 'hard_filter':
            for k, v in payload.items():
                if v is not None:
                    filters[k] = v
        elif ttype == 'attribute_recall':
            trigger_recall = True
            for k, v in payload.items():
                if k in ('recallExpansion', 'preferences', 'keywords'):
                    if k == 'recallExpansion':
                        recall_expansion.update(v or {})
                    elif k == 'preferences':
                        preferences.update(v or {})
                    elif k == 'keywords':
                        supplement.setdefault('keywords', [])
                        supplement['keywords'] = list(
                            dict.fromkeys((supplement.get('keywords') or []) + list(v or [])),
                        )
                elif v is not None and str(v).strip() != '':
                    supplement[k] = v
        elif ttype == 'soft_preference':
            trigger_recall = True
            prefs = payload.get('preferences') or {}
            preferences.update(prefs)
            exp = payload.get('recallExpansion') or {}
            for ek, ev in exp.items():
                if isinstance(ev, list):
                    recall_expansion.setdefault(ek, [])
                    recall_expansion[ek] = list(
                        dict.fromkeys((recall_expansion.get(ek) or []) + ev),
                    )
                else:
                    recall_expansion[ek] = ev

    if preferences:
        supplement['preferences'] = preferences
    if recall_expansion:
        supplement['recallExpansion'] = recall_expansion

    return {
        'filters': filters,
        'supplementJson': supplement,
        'preferences': preferences,
        'recallExpansion': recall_expansion,
        'triggerRecall': trigger_recall,
    }


def load_session(task_id: Optional[str]) -> dict:
    if not task_id:
        return {'tags': [], 'supplementJson': {}}
    task = RecognitionTask.objects.filter(task_id=task_id).first()
    if not task:
        return {'tags': [], 'supplementJson': {}}
    session = dict(task.nl_session_json or {})
    tags = session.get('tags') or []
    supplement = dict(task.query_supplement_json or {})
    return {'tags': tags, 'supplementJson': supplement, 'session': session}


def persist_session(
    task_id: str,
    *,
    tags: List[dict],
    supplement: dict,
) -> bool:
    try:
        task = RecognitionTask.objects.filter(task_id=task_id).first()
        if not task:
            return False
        task.nl_session_json = {'tags': tags}
        task.query_supplement_json = deepcopy(supplement or {})
        task.save(update_fields=['nl_session_json', 'query_supplement_json', 'updated_at'])
        return True
    except Exception:
        return False
