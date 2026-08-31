"""
比价召回流水线：智能卡片 → 向量召回（RecallService + ProductSPU）→ 客户端商品列表。

文档见 docs/RECALL_LAYER.md。路由见 recall.urls。
"""
from __future__ import annotations

from importlib import import_module
from typing import Any

__all__ = ['fetch_smart_cards', 'fetch_products', 'fetch_platform_summary', 'list_ranked_products']

_LAZY = {
    'fetch_smart_cards': ('compare.recall.smart_cards', 'fetch_smart_cards'),
    'fetch_products': ('compare.recall.service', 'fetch_products'),
    'fetch_platform_summary': ('compare.recall.service', 'fetch_platform_summary'),
    'list_ranked_products': ('compare.recall.service', 'list_ranked_products'),
}


def __getattr__(name: str) -> Any:
    if name not in _LAZY:
        raise AttributeError(f'module {__name__!r} has no attribute {name!r}')
    mod_path, attr = _LAZY[name]
    return getattr(import_module(mod_path), attr)
