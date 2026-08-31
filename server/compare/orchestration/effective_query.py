"""合并识图 query_item 与 NL supplement，供召回 / 重排读取。"""
from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict, Optional


def _non_empty_str(val: Any) -> str:
    if val is None:
        return ''
    return str(val).strip()


def deep_merge_dict(base: dict, overlay: dict) -> dict:
    """浅层合并；overlay 中非空标量覆盖 base。"""
    out = deepcopy(base or {})
    for key, val in (overlay or {}).items():
        if val is None:
            continue
        if isinstance(val, str) and not val.strip():
            continue
        if isinstance(val, (list, dict)) and not val:
            continue
        out[key] = val
    return out


def build_effective_query(
    query_item: Optional[dict],
    attributes: Optional[dict],
    supplement: Optional[dict] = None,
) -> dict:
    """
    合并识图 query_item、attributes 与 NL supplement。
    类目锚点：优先保留 query_item 的 category / categoryL2（识图硬约束）。
    """
    qi = dict(query_item or {})
    attrs = dict(attributes or {})
    sup = dict(supplement or {})

    anchor_category = _non_empty_str(
        qi.get('category') or qi.get('categoryL2') or attrs.get('categoryL2')
    )

    merged_attrs: Dict[str, Any] = {}
    for key in (
        'brand', 'color', 'storage', 'spec', 'material', 'scene', 'model',
        'categoryL1', 'categoryL2', 'categoryL3', 'category',
    ):
        val = _non_empty_str(sup.get(key)) or _non_empty_str(attrs.get(key)) or _non_empty_str(qi.get(key))
        if val:
            merged_attrs[key] = val

    if anchor_category:
        merged_attrs['category'] = anchor_category
        merged_attrs['categoryL2'] = anchor_category

    title = (
        _non_empty_str(sup.get('title'))
        or _non_empty_str(qi.get('title'))
        or _non_empty_str(attrs.get('model'))
    )
    if title:
        merged_attrs['title'] = title

    for key in ('keywords', 'categoryHint', 'recallExpansion', 'preferences'):
        if sup.get(key):
            merged_attrs[key] = sup[key]

    merged_qi = deep_merge_dict(qi, {
        k: v for k, v in merged_attrs.items()
        if k not in ('keywords', 'categoryHint', 'recallExpansion', 'preferences')
    })
    if anchor_category:
        merged_qi['category'] = anchor_category
        merged_qi['categoryL2'] = anchor_category

    return {
        'query_item': merged_qi,
        'attributes': merged_attrs,
        'supplement': sup,
        'anchor_category': anchor_category,
    }


def body_field(body: dict, *keys: str):
    """读取请求体字段；区分「显式传空值」与「未传参」。"""
    for key in keys:
        if key in body:
            return body[key]
    return None


def supplement_key_in_body(body: dict) -> bool:
    return 'supplementJson' in body or 'supplement_json' in body


def supplement_from_body(body: dict, task: Any = None) -> dict:
    """从请求体 / 任务读取 supplement。

    若 body 显式含 supplementJson / supplement_json（含空 dict），使用 body 值，
    不回退 DB。仅当请求体未带 supplement 字段时才读 task.query_supplement_json。
    """
    if supplement_key_in_body(body):
        raw = body['supplementJson'] if 'supplementJson' in body else body.get('supplement_json')
        return dict(raw) if isinstance(raw, dict) else {}
    if task is not None:
        stored = getattr(task, 'query_supplement_json', None) or {}
        if isinstance(stored, dict) and stored:
            return dict(stored)
    return {}
