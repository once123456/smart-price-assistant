"""Item-Alignment 打分 Provider。默认 rec 重排；ENABLE_REC_RERANK=false 时用本规则 stub。"""
from typing import List


class NoOpAlignmentScorer:
    name = 'off'

    def rerank(self, candidates: List[dict], query_item: dict) -> List[dict]:
        return candidates


class RuleAlignmentScorer:
    name = 'rule_v1'

    def rerank(self, candidates: List[dict], query_item: dict) -> List[dict]:
        if not candidates or not query_item:
            return candidates
        title = (query_item.get('title') or '').lower()
        brand = (query_item.get('brand') or '').lower()
        category = (query_item.get('category') or '').lower()
        keywords = [
            w for w in (title + ' ' + brand + ' ' + category).split() if len(w) > 1
        ]

        def score_item(item: dict) -> float:
            title = (item.get('title') or item.get('name') or '').strip()
            text = (
                title
                + ' '
                + ' '.join(item.get('tags') or [])
            ).lower()
            s = 0.0
            for kw in keywords:
                if kw in text:
                    s += 1.0
            if brand and brand in text:
                s += 2.0
            return s

        return sorted(candidates, key=score_item, reverse=True)


class HttpAlignmentScorer:
    """预留：ALIGNMENT_BACKEND=http 时对接独立 alignment 服务。"""

    name = 'http_alignment'

    def rerank(self, candidates: List[dict], query_item: dict) -> List[dict]:
        raise NotImplementedError('HttpAlignmentScorer not implemented')
