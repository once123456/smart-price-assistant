"""首页 Item-Alignment 精排：委托 registry alignment scorer（默认 rec RerankService）。"""
import logging

from compare.providers.registry import get_alignment_scorer

logger = logging.getLogger(__name__)


def alignment_rerank(candidates: list, query_item: dict) -> list:
    if not candidates:
        return candidates
    scorer = get_alignment_scorer()
    try:
        return scorer.rerank(candidates, query_item or {})
    except Exception as e:
        logger.warning('alignment_rerank failed, fallback to original order: %s', e)
        return candidates
