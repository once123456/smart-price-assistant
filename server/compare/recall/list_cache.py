"""比价列表全量排序结果短时缓存，避免翻页重复召回/重排。

注意：进程内 dict，多 worker / 多实例部署时缓存不共享；生产多进程请调低 TTL 或改 Redis。
"""
from __future__ import annotations

import copy
import hashlib
import json
import time
from threading import Lock
from typing import Any, Optional

from django.conf import settings

from compare.orchestration.effective_query import supplement_key_in_body

_LOCK = Lock()
_CACHE: dict[str, dict[str, Any]] = {}


def _ttl_seconds() -> int:
    return int(getattr(settings, 'PRODUCTS_LIST_CACHE_TTL', 300))


def _platform_keys_for_cache(body: dict) -> list[str]:
    from compare.recall.mapper import normalize_platform_key

    raw = body.get('platforms')
    keys: list[str] = []
    if isinstance(raw, list):
        keys.extend(normalize_platform_key(str(p)) for p in raw if str(p).strip())
    single = (body.get('platform') or '').strip()
    if single:
        keys.append(normalize_platform_key(single))
    return sorted({k for k in keys if k})


def list_cache_key(body: dict, *, task_version: int | None = None) -> str:
    """同一 task + version + 排序/筛选/卡片动作 共用一个全量列表。

    说明：task attributes 变更会 bump version（mobile PATCH），将 version 纳入 key
    可避免“改参数后列表仍命中旧缓存”。
    """
    card = body.get('cardId')
    if not card and isinstance(body.get('cardAction'), dict):
        card = body['cardAction'].get('type')
    from compare.recall.engine import recall_backend_name

    payload = {
        'taskId': body.get('taskId'),
        'taskVersion': task_version,
        'recallBackend': recall_backend_name(),
        'filters': body.get('filters') or {},
        'sort': (body.get('sort') or '').strip(),
        'sortBy': (body.get('sortBy') or '').strip(),
        'sortOrder': (body.get('sortOrder') or body.get('sortDir') or '').strip(),
        'cardId': card or '',
        'platform': (body.get('platform') or '').strip(),
        'platforms': _platform_keys_for_cache(body),
        'supplementJson': (
            (body['supplementJson'] if 'supplementJson' in body else body.get('supplement_json'))
            if supplement_key_in_body(body)
            else {'__from_db__': True}
        ),
        'nlTags': body.get('nlTags') or body.get('nl_tags') or [],
        'triggerRecall': bool(body.get('triggerRecall')),
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def _shallow_copy_items(items: list[dict]) -> list[dict]:
    return [dict(it) for it in items]


def get_cached_ranked_list(key: str) -> Optional[tuple]:
    with _LOCK:
        entry = _CACHE.get(key)
        if not entry:
            return None
        if time.time() - entry['ts'] > _ttl_seconds():
            del _CACHE[key]
            return None
        items, label, meta = entry['data']
        meta_copy = dict(meta) if isinstance(meta, dict) else meta
        return _shallow_copy_items(items), label, meta_copy


def set_cached_ranked_list(key: str, items: list, recall_label: str, rerank_meta: Optional[dict]) -> None:
    with _LOCK:
        meta_copy = dict(rerank_meta) if isinstance(rerank_meta, dict) else rerank_meta
        _CACHE[key] = {
            'ts': time.time(),
            'data': (_shallow_copy_items(items), recall_label, meta_copy),
        }


def clear_list_cache() -> None:
    """测试或管理用途。"""
    with _LOCK:
        _CACHE.clear()


def recall_cache_key(
    task_id: str,
    *,
    task_version: int,
    card_id: str = '',
    supplement_json: dict | None = None,
    trigger_recall: bool = False,
) -> str:
    from compare.recall.engine import recall_backend_name

    payload = {
        'kind': 'recall_only',
        'taskId': task_id,
        'taskVersion': task_version,
        'recallBackend': recall_backend_name(),
        'cardId': card_id or '',
        'supplementJson': supplement_json or {},
        'triggerRecall': bool(trigger_recall),
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def get_cached_recall_items(key: str) -> Optional[tuple]:
    with _LOCK:
        entry = _CACHE.get(f'recall:{key}')
        if not entry:
            return None
        if time.time() - entry['ts'] > _ttl_seconds():
            del _CACHE[f'recall:{key}']
            return None
        items, label = entry['data']
        return _shallow_copy_items(items), label


def set_cached_recall_items(key: str, items: list, recall_label: str) -> None:
    with _LOCK:
        _CACHE[f'recall:{key}'] = {
            'ts': time.time(),
            'data': (_shallow_copy_items(items), recall_label),
        }


def platform_ai_cache_key(task_id: str, *, task_version: int, device_id: str = '') -> str:
    payload = {
        'kind': 'platform_ai',
        'taskId': task_id,
        'taskVersion': task_version,
        'deviceId': (device_id or '').strip(),
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def get_cached_platform_ai(key: str) -> Optional[dict]:
    with _LOCK:
        entry = _CACHE.get(f'platform_ai:{key}')
        if not entry:
            return None
        if time.time() - entry['ts'] > _ttl_seconds():
            del _CACHE[f'platform_ai:{key}']
            return None
        return dict(entry['data'])


def set_cached_platform_ai(key: str, data: dict) -> None:
    with _LOCK:
        _CACHE[f'platform_ai:{key}'] = {
            'ts': time.time(),
            'data': dict(data),
        }


def invalidate_platform_ai_cache(key: str) -> None:
    """用户优惠勾选变更后清除平台 AI 缓存，避免文案基于旧价。"""
    with _LOCK:
        _CACHE.pop(f'platform_ai:{key}', None)
