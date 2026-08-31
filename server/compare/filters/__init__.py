"""客户端 ProductFilters 与列表筛选的统一实现。"""
from compare.filters.product_filters import (
    apply_adapter_post_filters,
    apply_product_filters,
    client_filters_to_rec,
    extract_adapter_meta,
    merge_filter_keywords_into_structured,
    merge_query_item_into_structured,
)

__all__ = [
    'apply_adapter_post_filters',
    'apply_product_filters',
    'client_filters_to_rec',
    'extract_adapter_meta',
    'merge_filter_keywords_into_structured',
    'merge_query_item_into_structured',
]
