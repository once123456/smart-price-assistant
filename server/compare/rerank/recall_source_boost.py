"""关键词 / 类目规则召回在重排中的曝光加权。"""
from __future__ import annotations

from django.conf import settings

# 参与曝光加权的召回通路（不含纯 vector）
KEYWORD_RECALL_SOURCES = frozenset({
    'category_rules',
    'keyword',
    'category',
    'rule_expand',
    'home_keyword',
})

_DEFAULT_SCORE_BONUS: dict[str, float] = {
    'category_rules': 0.42,
    'keyword': 0.36,
    'home_keyword': 0.32,
    'category': 0.28,
    'rule_expand': 0.24,
}

_DEFAULT_RERANK_CHANNEL_BONUS: dict[str, float] = {
    'category_rules': 3.2,
    'keyword': 2.8,
    'home_keyword': 2.5,
    'category': 2.2,
    'rule_expand': 2.0,
    'text_recall': 2.4,
    'vector': 0.8,
    'vector_recall': 0.8,
}


def _score_bonus_map() -> dict[str, float]:
    custom = getattr(settings, 'RECALL_KEYWORD_EXPOSURE_BONUS', None)
    if isinstance(custom, dict) and custom:
        merged = dict(_DEFAULT_SCORE_BONUS)
        merged.update({str(k).lower(): float(v) for k, v in custom.items()})
        return merged
    return _DEFAULT_SCORE_BONUS


def is_keyword_recall_source(source: str | None) -> bool:
    return (source or '').strip().lower() in KEYWORD_RECALL_SOURCES


def exposure_score_bonus(source: str | None) -> float:
    return _score_bonus_map().get((source or '').strip().lower(), 0.0)


def boost_item_recall_exposure(item: dict) -> dict:
    """抬高 recallScore，供 rec RuleScorer._source_score 使用。"""
    src = (item.get('recallSource') or item.get('recall_source') or '').lower()
    bonus = exposure_score_bonus(src)
    if bonus <= 0:
        return item
    base = float(item.get('recallScore') or item.get('recall_score') or 0)
    boosted = min(1.0, base + bonus)
    item['recallScore'] = boosted
    item['recall_score'] = boosted
    return item


def apply_recall_exposure_to_items(items: list[dict]) -> list[dict]:
    if not items:
        return items
    return [boost_item_recall_exposure(dict(it)) for it in items]


def recommend_rank_score(item: dict) -> float:
    """rule_v1 回退重排：在评分/销量/价格基础上叠加关键词召回曝光。"""
    rating = float(item.get('rating') or 0)
    sales = float(item.get('sales') or 0)
    price = float(item.get('price') or 0)
    base = rating * 0.4 + sales * 0.00001 - price * 0.001
    recall = float(item.get('recallScore') or 0)
    src = (item.get('recallSource') or '').lower()
    bonus = exposure_score_bonus(src)
    return base + recall * 0.2 + bonus * 2.0


def rerank_channel_bonus_map() -> dict[str, float]:
    """供 vendor RuleScorer.RECALL_CHANNEL_BONUS 合并使用。"""
    return dict(_DEFAULT_RERANK_CHANNEL_BONUS)
