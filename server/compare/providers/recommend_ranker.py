"""综合推荐重排 Provider（比价列表 sort=recommend）。默认规则 stub；自研模型见 RECOMMEND_RANK_HTTP_URL。"""
from typing import List

from compare.rerank.recall_source_boost import (
    apply_recall_exposure_to_items,
    recommend_rank_score,
)


class RuleRecommendRanker:
    """
    开发期 stub；关键词/类目规则召回叠加曝光加权。
    """

    name = 'rule_v1'

    def rerank(self, candidates: List[dict], context: dict) -> List[dict]:
        if not candidates:
            return candidates
        boosted = apply_recall_exposure_to_items(candidates)
        return sorted(boosted, key=recommend_rank_score, reverse=True)


class HttpRecommendRanker:
    """预留：RECOMMEND_RANK_HTTP_URL 对接自研综合推荐模型。"""

    name = 'http_recommend'

    def __init__(self, url: str):
        self.url = url

    def rerank(self, candidates: List[dict], context: dict) -> List[dict]:
        raise NotImplementedError('HttpRecommendRanker not implemented')
