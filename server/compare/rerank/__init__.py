"""rec 重排适配层：桥接 Django ProductItem 与 rec RerankService。"""
from compare.rerank.service import rerank_product_items

__all__ = ['rerank_product_items']
