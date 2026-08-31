"""首页个性化重排 Provider（基于用户识物历史，非当前拍摄 task）。"""
from typing import List


def _history_profile(context: dict) -> dict:
    attrs = context.get('attributes') or {}
    meta = attrs.get('_profile') or {}
    return {
        'brands': [b.lower() for b in meta.get('brands') or [] if b],
        'categories': [c.lower() for c in meta.get('categories') or [] if c],
    }


class RuleHomePersonalizer:
    """开发期 stub：按历史品牌/品类偏好与商品标题匹配度排序。"""

    name = 'rule_home'

    def rerank(self, candidates: List[dict], context: dict) -> List[dict]:
        if not candidates:
            return candidates
        profile = _history_profile(context)
        brands = profile['brands']
        categories = profile['categories']

        def score_item(item: dict) -> float:
            title = (item.get('title') or item.get('name') or '').lower()
            s = float(item.get('rating') or 0) * 0.3 + float(item.get('sales') or 0) * 0.00001
            for b in brands:
                if b in title:
                    s += 3.0
            for c in categories:
                if len(c) >= 2 and c[:2] in title:
                    s += 2.0
            return s

        return sorted(candidates, key=score_item, reverse=True)


class AlignmentHomePersonalizer:
    """历史兴趣 query_item 与候选商品 Item-Alignment（非单次拍摄）。"""

    name = 'alignment'

    def rerank(self, candidates: List[dict], context: dict) -> List[dict]:
        from compare.home.alignment import alignment_rerank

        return alignment_rerank(candidates, context.get('query_item') or {})


class HttpHomePersonalizer:
    """预留：HOME_PERSONALIZED_HTTP_URL 对接首页自研个性化模型。"""

    name = 'http_home'

    def __init__(self, url: str):
        self.url = url

    def rerank(self, candidates: List[dict], context: dict) -> List[dict]:
        raise NotImplementedError('HttpHomePersonalizer not implemented')
