"""调用 rec RerankService，失败时返回 None 供 fallback。"""
from __future__ import annotations

import logging
from typing import Any, Optional

from django.conf import settings

from compare.rerank.mapper import (
    apply_flat_order,
    build_rerank_request,
    flatten_rerank_response,
)
from compare.rerank.path import ensure_rec_on_path
from compare.rerank.recall_source_boost import apply_recall_exposure_to_items

logger = logging.getLogger(__name__)

_RERANK_VERSION = 'rec_v0.2.2'
_REC_RUNTIME_OK: Optional[bool] = None


def _rec_runtime_ok() -> bool:
    """rec 包需 Python 3.10+（priceai 若为 3.8 将自动回退 rule_v1）。"""
    global _REC_RUNTIME_OK
    if _REC_RUNTIME_OK is not None:
        return _REC_RUNTIME_OK
    import sys

    if sys.version_info < (3, 10):
        logger.warning(
            'rec rerank requires Python 3.10+ (current %s.%s); using rule_v1 fallback',
            sys.version_info.major,
            sys.version_info.minor,
        )
        _REC_RUNTIME_OK = False
        return False
    try:
        ensure_rec_on_path()
        from rerank.rerank_service import rerank_dict  # noqa: F401

        _REC_RUNTIME_OK = True
    except Exception as exc:
        logger.warning('rec rerank import failed: %s', exc)
        _REC_RUNTIME_OK = False
    return _REC_RUNTIME_OK


def rec_rerank_enabled() -> bool:
    if not getattr(settings, 'ENABLE_REC_RERANK', True):
        return False
    return _rec_runtime_ok()


def rerank_product_items(
    items: list[dict],
    *,
    query_item: dict | None = None,
    attributes: dict | None = None,
    filters: dict | None = None,
    supplement_json: dict | None = None,
    task_id: str = '',
) -> tuple:
    """
    使用 rec 重排 ProductItem 列表。
    返回 (ordered_items, meta)；meta 含 rerankProvider / rerankVersion / latency_ms。
  失败返回 (items, None)。
    """
    if not items:
        return items, None

    items = apply_recall_exposure_to_items(items)

    if not rec_rerank_enabled():
        return items, None

    top_k = int(getattr(settings, 'REC_RERANK_TOP_K', 30) or 30)
    debug = bool(getattr(settings, 'REC_RERANK_DEBUG', False))

    request = build_rerank_request(
        items,
        query_item=query_item,
        attributes=attributes,
        filters=filters,
        supplement_json=supplement_json,
        task_id=task_id,
        top_k=top_k,
        debug=debug,
    )
    adapter_meta = request.pop('_adapter_meta', {}) or {}

    try:
        ensure_rec_on_path()
        from rerank.rerank_service import rerank_dict

        response = rerank_dict(request)
    except Exception as exc:
        logger.warning('rec rerank failed, caller should fallback: %s', exc)
        return items, None

    meta_block = response.get('meta') if isinstance(response.get('meta'), dict) else {}
    status = meta_block.get('status', '')
    if status == 'failed' and not flatten_rerank_response(response):
        logger.warning('rec rerank status=failed with no candidates')
        return items, None

    ordered_ids = flatten_rerank_response(response)
    ordered = apply_flat_order(items, ordered_ids)
    from compare.filters.product_filters import apply_adapter_post_filters

    ordered = apply_adapter_post_filters(ordered, adapter_meta)

    prefs = (supplement_json or {}).get('preferences') or {}
    if prefs:
        from compare.rerank.preference_boost import apply_preference_boost

        ordered = apply_preference_boost(ordered, prefs)

    meta = {
        'rerankProvider': _RERANK_VERSION,
        'rerankVersion': meta_block.get('rerank_version') or 'v0.2.2',
        'latencyMs': meta_block.get('latency_ms'),
        'candidateCountIn': meta_block.get('candidate_count_in'),
        'candidateCountOut': meta_block.get('candidate_count_out'),
    }
    return ordered, meta
