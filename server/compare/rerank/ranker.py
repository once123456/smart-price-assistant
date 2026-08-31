"""rec 重排 Provider，供 registry 注册。"""
from __future__ import annotations

import logging
from typing import Callable, List, Optional

from compare.providers.recommend_ranker import RuleRecommendRanker
from compare.rerank.service import rec_rerank_enabled, rerank_product_items

logger = logging.getLogger(__name__)


def _rerank_via_rec_or_fallback(
    candidates: List[dict],
    *,
    query_item: dict,
    attributes: Optional[dict],
    filters: Optional[dict],
    task_id: str,
    fallback: Callable[[List[dict]], List[dict]],
    context: Optional[dict] = None,
    log_label: str = 'rec',
) -> List[dict]:
    if not candidates:
        return candidates
    if not rec_rerank_enabled():
        return fallback(candidates)

    ordered, meta = rerank_product_items(
        candidates,
        query_item=query_item or {},
        attributes=attributes or {},
        filters=filters,
        supplement_json=(context or {}).get('supplement_json') if context else None,
        task_id=task_id,
    )
    if meta is None:
        logger.info('%s rerank fallback to rule_v1', log_label)
        return fallback(ordered)
    if context is not None:
        context['_rerank_meta'] = meta
    return ordered


class RecRecommendRanker:
    """比价列表 sort=recommend：委托 rec RerankService。"""

    name = 'rec_v0_recommend'

    def rerank(self, candidates: List[dict], context: dict) -> List[dict]:
        rule = RuleRecommendRanker()

        def _fallback(items: List[dict]) -> List[dict]:
            return rule.rerank(items, context)

        return _rerank_via_rec_or_fallback(
            candidates,
            query_item=context.get('query_item'),
            attributes=context.get('attributes'),
            filters=context.get('filters'),
            task_id=str(context.get('taskId') or ''),
            fallback=_fallback,
            context=context,
            log_label='rec recommend',
        )


class RecAlignmentScorer:
    """首页 / Alignment：与综合推荐共用 rec 引擎。"""

    name = 'rec_v0_alignment'

    def rerank(self, candidates: List[dict], query_item: dict) -> List[dict]:
        from compare.providers.alignment_scorer import RuleAlignmentScorer

        rule = RuleAlignmentScorer()

        def _fallback(items: List[dict]) -> List[dict]:
            return rule.rerank(items, query_item or {})

        return _rerank_via_rec_or_fallback(
            candidates,
            query_item=query_item or {},
            attributes={},
            filters=None,
            task_id='home_alignment',
            fallback=_fallback,
            log_label='rec alignment',
        )
