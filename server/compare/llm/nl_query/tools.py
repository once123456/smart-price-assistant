"""NL 查询 Agent 工具定义与无 DB 副作用的执行器。"""
import json
import uuid
from copy import deepcopy
from typing import Any, Dict, List

from compare.llm.nl_query.session import (
    hard_filter_label_for_key,
    merge_tags,
    new_tag_id,
    _SOFT_PREF_LABELS,
    _SORT_LABELS,
)

NL_TOOL_SCHEMAS = [
    {
        'type': 'function',
        'function': {
            'name': 'apply_hard_filters',
            'description': '设置硬性筛选条件（价格、颜色、品牌、容量、店铺等），由系统执行过滤，不要用自然语言筛选',
            'parameters': {
                'type': 'object',
                'properties': {
                    'maxPrice': {'type': 'number'},
                    'minPrice': {'type': 'number'},
                    'color': {'type': 'string'},
                    'brand': {'type': 'string'},
                    'storage': {'type': 'string'},
                    'minRating': {'type': 'number'},
                    'keyword': {'type': 'string'},
                    'excludeBrands': {
                        'type': 'array',
                        'items': {'type': 'string'},
                    },
                    'shop': {'type': 'string'},
                    'platformInclude': {
                        'type': 'array',
                        'items': {'type': 'string'},
                    },
                    'tagLabel': {'type': 'string', 'description': '展示用短标签，如「2000元以下」'},
                },
                'additionalProperties': False,
            },
        },
    },
    {
        'type': 'function',
        'function': {
            'name': 'update_query_supplement',
            'description': '增量更新 NL 补充查询（用于扩召/改属性），不覆盖识图原始 query_item',
            'parameters': {
                'type': 'object',
                'properties': {
                    'brand': {'type': 'string'},
                    'color': {'type': 'string'},
                    'storage': {'type': 'string'},
                    'spec': {'type': 'string'},
                    'material': {'type': 'string'},
                    'scene': {'type': 'string'},
                    'categoryHint': {'type': 'string'},
                    'model': {'type': 'string'},
                    'keywords': {
                        'type': 'array',
                        'items': {'type': 'string'},
                    },
                    'tagLabel': {'type': 'string'},
                },
                'additionalProperties': False,
            },
        },
    },
    {
        'type': 'function',
        'function': {
            'name': 'append_soft_preference',
            'description': '追加模糊软偏好（适合送礼、性价比、轻薄等），触发扩召与重排加权',
            'parameters': {
                'type': 'object',
                'properties': {
                    'gift': {'type': 'number', 'description': '送礼偏好 0-1'},
                    'value_for_money': {'type': 'number', 'description': '性价比 0-1'},
                    'lightweight': {'type': 'number', 'description': '轻薄便携 0-1'},
                    'camera_focus': {'type': 'number', 'description': '拍照影像 0-1'},
                    'self_operated': {'type': 'number', 'description': '自营偏好 0-1'},
                    'keywordPaths': {
                        'type': 'array',
                        'items': {'type': 'string'},
                    },
                    'ruleTags': {
                        'type': 'array',
                        'items': {'type': 'string'},
                    },
                    'tagLabel': {'type': 'string'},
                },
                'additionalProperties': False,
            },
        },
    },
    {
        'type': 'function',
        'function': {
            'name': 'set_list_sort',
            'description': '设置列表排序方式',
            'parameters': {
                'type': 'object',
                'properties': {
                    'sortBy': {
                        'type': 'string',
                        'enum': [
                            'price_asc', 'price_desc', 'good_rate',
                            'sales', 'recommend',
                        ],
                    },
                    'tagLabel': {'type': 'string', 'description': '排序展示标签'},
                },
                'required': ['sortBy'],
                'additionalProperties': False,
            },
        },
    },
    {
        'type': 'function',
        'function': {
            'name': 'emit_nl_tag',
            'description': '为当前轮条件生成可展示标签（若其他工具未提供 tagLabel 可调用）',
            'parameters': {
                'type': 'object',
                'properties': {
                    'label': {'type': 'string'},
                    'type': {
                        'type': 'string',
                        'enum': ['hard_filter', 'soft_preference', 'attribute_recall', 'sort_only'],
                    },
                    'payload': {'type': 'object'},
                },
                'required': ['label', 'type'],
                'additionalProperties': False,
            },
        },
    },
]

# 向后兼容别名（LLM 偶发旧工具名）
NL_TOOL_SCHEMAS.extend([
    {
        'type': 'function',
        'function': {
            'name': 'apply_list_filters',
            'description': '（兼容）同 apply_hard_filters',
            'parameters': deepcopy(NL_TOOL_SCHEMAS[0]['function']['parameters']),
        },
    },
    {
        'type': 'function',
        'function': {
            'name': 'update_product_attributes',
            'description': '（兼容）同 update_query_supplement',
            'parameters': deepcopy(NL_TOOL_SCHEMAS[1]['function']['parameters']),
        },
    },
])

_SUPPLEMENT_KEYS = frozenset({
    'brand', 'color', 'storage', 'spec', 'material', 'scene',
    'categoryHint', 'model', 'keywords',
})

_FILTER_KEYS = frozenset({
    'maxPrice', 'minPrice', 'color', 'brand', 'storage', 'minRating', 'keyword',
    'excludeBrands', 'shop', 'platformInclude',
})

_PREFERENCE_KEYS = frozenset({
    'gift', 'value_for_money', 'lightweight', 'camera_focus', 'self_operated',
})


class NlToolState:
    """单次 Agent 运行内累积工具结果。"""

    def __init__(self, existing_tags: List[dict] | None = None):
        self.supplement: Dict[str, Any] = {}
        self.filters: Dict[str, Any] = {}
        self.sort_by: str = ''
        self.preferences: Dict[str, float] = {}
        self.recall_expansion: Dict[str, Any] = {}
        self.tags: List[dict] = list(existing_tags or [])
        self.intents: set[str] = set()
        self.trigger_recall: bool = False
        self._pending_tag: dict | None = None

    def _push_tag(self, label: str, tag_type: str, payload: dict) -> dict:
        tag = {
            'id': new_tag_id(),
            'label': label,
            'type': tag_type,
            'payload': deepcopy(payload),
        }
        self.tags = merge_tags(self.tags, tag)
        self._pending_tag = tag
        return tag

    def merge_hard_filters(self, payload: dict) -> dict:
        raw = dict(payload or {})
        single_label = (raw.pop('tagLabel', None) or '').strip()
        applied: Dict[str, Any] = {}
        for k, v in raw.items():
            if k in _FILTER_KEYS and v is not None:
                if k == 'excludeBrands' and not v:
                    continue
                self.filters[k] = v
                applied[k] = v
        if applied:
            self.intents.add('hard_filter')
            if len(applied) == 1 and single_label:
                key = next(iter(applied))
                self._push_tag(single_label, 'hard_filter', {key: applied[key]})
            else:
                for key, val in applied.items():
                    lbl = single_label if len(applied) == 1 else hard_filter_label_for_key(key, val)
                    self._push_tag(lbl, 'hard_filter', {key: val})
        return {'ok': True, 'filters': deepcopy(self.filters)}

    def merge_supplement(self, payload: dict) -> dict:
        label = (payload or {}).pop('tagLabel', None) or ''
        applied: Dict[str, Any] = {}
        for k, v in (payload or {}).items():
            if k in _SUPPLEMENT_KEYS and v is not None:
                if k == 'keywords' and not v:
                    continue
                if k == 'keywords':
                    existing = self.supplement.get('keywords') or []
                    self.supplement['keywords'] = list(
                        dict.fromkeys(existing + list(v)),
                    )
                else:
                    self.supplement[k] = v
                applied[k] = self.supplement.get(k, v)
        if applied:
            self.intents.add('attribute_recall')
            self.trigger_recall = True
            if not label:
                label = ' '.join(str(v) for v in applied.values() if v)[:20] or '属性补充'
            self._push_tag(label, 'attribute_recall', applied)
        return {'ok': True, 'supplement': deepcopy(self.supplement)}

    def append_preference(self, payload: dict) -> dict:
        label = (payload or {}).pop('tagLabel', None) or ''
        prefs: Dict[str, float] = {}
        expansion: Dict[str, Any] = {}
        for k, v in (payload or {}).items():
            if k in _PREFERENCE_KEYS and v is not None:
                prefs[k] = float(v)
            elif k == 'keywordPaths' and v:
                expansion.setdefault('keywordPaths', [])
                expansion['keywordPaths'] = list(
                    dict.fromkeys((expansion.get('keywordPaths') or []) + list(v)),
                )
            elif k == 'ruleTags' and v:
                expansion.setdefault('ruleTags', [])
                expansion['ruleTags'] = list(
                    dict.fromkeys((expansion.get('ruleTags') or []) + list(v)),
                )
        if prefs:
            self.preferences.update(prefs)
            self.supplement['preferences'] = deepcopy(self.preferences)
        if expansion:
            cur = self.supplement.get('recallExpansion') or {}
            for ek, ev in expansion.items():
                if isinstance(ev, list):
                    cur.setdefault(ek, [])
                    cur[ek] = list(dict.fromkeys((cur.get(ek) or []) + ev))
                else:
                    cur[ek] = ev
            self.supplement['recallExpansion'] = cur
            self.recall_expansion = cur
        if prefs or expansion:
            self.intents.add('soft_preference')
            self.trigger_recall = True
            if len(prefs) <= 1 and label:
                tag_payload: Dict[str, Any] = {'preferences': prefs}
                if expansion:
                    tag_payload['recallExpansion'] = expansion
                self._push_tag(
                    label or next(iter(prefs.keys()), '偏好'),
                    'soft_preference',
                    tag_payload,
                )
            else:
                for pk, pv in prefs.items():
                    pref_exp = {}
                    if expansion and expansion.get('ruleTags'):
                        pref_exp = {'ruleTags': expansion.get('ruleTags')}
                    self._push_tag(
                        _SOFT_PREF_LABELS.get(pk, pk),
                        'soft_preference',
                        {'preferences': {pk: pv}, 'recallExpansion': pref_exp},
                    )
        return {'ok': True, 'preferences': deepcopy(self.preferences)}

    def set_sort(self, payload: dict) -> dict:
        raw = dict(payload or {})
        sb = (raw.get('sortBy') or '').strip()
        tag_label = (raw.get('tagLabel') or '').strip()
        if sb:
            self.sort_by = str(sb)
            self.intents.add('sort_only')
            lbl = tag_label or _SORT_LABELS.get(sb, sb)
            self._push_tag(lbl, 'sort_only', {'sortBy': sb})
        return {'ok': True, 'sortBy': self.sort_by}

    def emit_tag(self, payload: dict) -> dict:
        label = (payload or {}).get('label') or ''
        tag_type = (payload or {}).get('type') or 'hard_filter'
        tag_payload = (payload or {}).get('payload') or {}
        if label:
            self._push_tag(label, tag_type, tag_payload)
        return {'ok': True, 'tag': deepcopy(self._pending_tag)}

    @staticmethod
    def _auto_filter_label(applied: dict) -> str:
        parts: list[str] = []
        if applied.get('maxPrice') is not None:
            parts.append(f"{int(applied['maxPrice'])}元以下")
        if applied.get('minPrice') is not None:
            parts.append(f"{int(applied['minPrice'])}元以上")
        if applied.get('color'):
            parts.append(str(applied['color']))
        if applied.get('brand'):
            parts.append(str(applied['brand']))
        if applied.get('storage'):
            parts.append(str(applied['storage']))
        if applied.get('shop'):
            parts.append(str(applied['shop']))
        return ' · '.join(parts) or '筛选'

    def resolve_intent(self) -> str:
        if len(self.intents) > 1:
            return 'mixed'
        if self.intents:
            return next(iter(self.intents))
        return 'hard_filter'


def make_nl_tool_executor(state: NlToolState):
    def execute(name: str, args: dict) -> str:
        if name in ('apply_hard_filters', 'apply_list_filters'):
            out = state.merge_hard_filters(args)
        elif name in ('update_query_supplement', 'update_product_attributes'):
            out = state.merge_supplement(args)
        elif name == 'append_soft_preference':
            out = state.append_preference(args)
        elif name == 'set_list_sort':
            out = state.set_sort(args)
        elif name == 'emit_nl_tag':
            out = state.emit_tag(args)
        else:
            out = {'error': f'unknown tool: {name}'}
        return json.dumps(out, ensure_ascii=False)

    return execute
