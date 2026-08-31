"""多路召回融合：向量 + 关键词 + 类目 + 规则扩召（热门兜底默认关闭）。"""
from __future__ import annotations

import logging
from typing import Optional

from django.conf import settings

from compare.recall.catalog_search import (
    recall_spus_by_category,
    recall_spus_by_category_rules,
    recall_spus_by_keywords,
)
from compare.recall.engine import RecallHit
from compare.recall.rules import expand_keywords_for_brand, keywords_for_rule_tags
from compare.rerank.recall_source_boost import exposure_score_bonus

logger = logging.getLogger(__name__)

RRF_K = 60
MIN_FUSED_HITS = 15

PATH_WEIGHTS = {
    'vector': 1.0,
    'category_rules': 1.08,
    'keyword': 1.05,
    'category': 1.0,
    'rule_expand': 0.95,
}


def _should_multi_path(supplement: dict | None, trigger_recall: bool = False) -> bool:
    if trigger_recall:
        return True
    sup = supplement or {}
    if sup.get('recallExpansion'):
        return True
    if sup.get('keywords'):
        return True
    if sup.get('preferences'):
        return True
    for key in ('brand', 'storage', 'color', 'categoryHint'):
        if sup.get(key):
            return True
    return False


def _collect_keywords(supplement: dict, anchor_category: str) -> list[str]:
    sup = supplement or {}
    words: list[str] = []
    for kw in sup.get('keywords') or []:
        if kw and str(kw).strip():
            words.append(str(kw).strip())
    expansion = sup.get('recallExpansion') or {}
    for path in expansion.get('keywordPaths') or []:
        if path and str(path).strip():
            words.append(str(path).strip())
    brand = (sup.get('brand') or '').strip()
    if brand:
        words.extend(expand_keywords_for_brand(brand))
    storage = (sup.get('storage') or '').strip()
    if storage:
        words.append(storage)
    color = (sup.get('color') or '').strip()
    if color:
        words.append(color)
    rule_tags = expansion.get('ruleTags') or []
    words.extend(keywords_for_rule_tags(rule_tags))
    prefs = sup.get('preferences') or {}
    if isinstance(prefs, dict):
        if prefs.get('lightweight', 0) >= 0.5:
            words.extend(keywords_for_rule_tags(['lightweight']))
        if prefs.get('gift', 0) >= 0.5:
            words.extend(keywords_for_rule_tags(['gift']))
        if prefs.get('camera_focus', 0) >= 0.5:
            words.extend(keywords_for_rule_tags(['camera_focus']))
    hint = (sup.get('categoryHint') or '').strip()
    if hint and hint not in words:
        words.insert(0, hint)
    if anchor_category and anchor_category not in words:
        words.insert(0, anchor_category)
    return list(dict.fromkeys(w for w in words if w))[:12]


def _collect_categories(supplement: dict, anchor_category: str) -> list[str]:
    sup = supplement or {}
    cats: list[str] = []
    hint = (sup.get('categoryHint') or '').strip()
    if hint:
        cats.append(hint)
    expansion = sup.get('recallExpansion') or {}
    for path in expansion.get('categoryPaths') or []:
        if path and str(path).strip():
            cats.append(str(path).strip())
    if anchor_category:
        cats.append(anchor_category)
    return list(dict.fromkeys(c for c in cats if c))


def fuse_recall_paths(
    path_hits: dict[str, list[RecallHit]],
    weights: dict[str, float] | None = None,
) -> list[RecallHit]:
    """RRF 融合多路召回，按 spu_id 去重。"""
    w = weights or PATH_WEIGHTS
    scores: dict[str, float] = {}
    best_hit: dict[str, RecallHit] = {}
    source_rank: dict[str, str] = {}

    for path, hits in path_hits.items():
        weight = float(w.get(path, 0.5))
        for rank, hit in enumerate(hits, start=1):
            spu_id = hit.spu.spu_id
            scores[spu_id] = scores.get(spu_id, 0.0) + weight / (RRF_K + rank)
            prev = best_hit.get(spu_id)
            if prev is None or hit.recall_score > prev.recall_score:
                best_hit[spu_id] = hit
            if path == 'vector' or spu_id not in source_rank:
                source_rank[spu_id] = hit.recall_source

    ordered_ids = sorted(scores.keys(), key=lambda sid: scores[sid], reverse=True)
    out: list[RecallHit] = []
    for spu_id in ordered_ids:
        hit = best_hit[spu_id]
        source = source_rank.get(spu_id, hit.recall_source)
        fused_score = scores[spu_id] + exposure_score_bonus(source)
        out.append(
            RecallHit(
                spu=hit.spu,
                skus=hit.skus,
                recall_score=fused_score,
                recall_source=source,
            ),
        )
    return out


def _resolve_anchor_internal(anchor_category: str, recognition_text: str) -> str:
    from compare.recall.product_categories import classify, resolve_internal_from_l2

    internal = classify(recognition_text) if recognition_text else '名称缺失'
    if internal in ('名称缺失', '其他') and anchor_category:
        hinted = resolve_internal_from_l2(anchor_category)
        if hinted:
            internal = hinted
    if internal in ('名称缺失', '其他') and recognition_text and '耳机' in recognition_text:
        internal = '耳机/音响'
    return internal


def _filter_vector_hits_for_anchor(
    vector_hits: list[RecallHit],
    *,
    anchor_category: str,
    recognition_text: str,
) -> list[RecallHit]:
    """识图已判定耳机等类目时，剔除向量通路中的 U 盘 / 手机等明显跨类结果。"""
    internal = _resolve_anchor_internal(anchor_category, recognition_text)
    if internal not in ('耳机/音响', 'U盘/存储', '手机'):
        return vector_hits

    from compare.recall.catalog_search import _spu_matches_category_internal

    kept = [
        h for h in vector_hits
        if _spu_matches_category_internal(h.spu, internal)
    ]
    if kept:
        logger.info(
            'vector filter for %s: %d -> %d',
            internal,
            len(vector_hits),
            len(kept),
        )
        return kept
    return vector_hits


def recall_with_multi_path(
    vector_hits: list[RecallHit],
    *,
    supplement: dict | None = None,
    anchor_category: str = '',
    trigger_recall: bool = False,
    recognition_text: str = '',
    per_path_limit: int = 80,
) -> tuple[list[RecallHit], str]:
    """
    在向量召回基础上融合类目规则 / 关键词 / 类目等通路。
    识图文本非空时默认启用 category_rules（product_categories.py）。
    """
    vector_hits = _filter_vector_hits_for_anchor(
        vector_hits,
        anchor_category=anchor_category,
        recognition_text=recognition_text,
    )
    path_hits: dict[str, list[RecallHit]] = {'vector': vector_hits}
    sup = supplement or {}

    rules_enabled = getattr(settings, 'RECALL_CATEGORY_RULES_ENABLED', True)
    rules_limit = int(getattr(settings, 'RECALL_CATEGORY_RULES_LIMIT', 120) or 120)
    query_text = (recognition_text or '').strip()
    if rules_enabled and (query_text or anchor_category):
        rule_hits = recall_spus_by_category_rules(
            query_text,
            min(rules_limit, per_path_limit * 2),
            anchor_l2=anchor_category,
        )
        if rule_hits:
            path_hits['category_rules'] = rule_hits

    if not _should_multi_path(supplement, trigger_recall):
        if len(path_hits) > 1:
            fused = fuse_recall_paths(path_hits)
            logger.info(
                'multi_path recall (category_rules): paths=%s fused=%d',
                list(path_hits.keys()),
                len(fused),
            )
            return fused, 'multi_path'
        return vector_hits, 'vector'

    keywords = _collect_keywords(sup, anchor_category)
    if keywords:
        path_hits['keyword'] = recall_spus_by_keywords(
            keywords, per_path_limit, recall_source='keyword',
        )

    categories = _collect_categories(sup, anchor_category)
    if categories:
        path_hits['category'] = recall_spus_by_category(
            categories, per_path_limit, recall_source='category',
        )

    rule_tags = (sup.get('recallExpansion') or {}).get('ruleTags') or []
    rule_words = keywords_for_rule_tags(rule_tags)
    if rule_words:
        path_hits['rule_expand'] = recall_spus_by_keywords(
            rule_words, per_path_limit, recall_source='rule_expand', base_score=0.42,
        )

    fused = fuse_recall_paths(path_hits)
    if (
        getattr(settings, 'ENABLE_HOT_FALLBACK_RECALL', False)
        and len(fused) < MIN_FUSED_HITS
        and anchor_category
    ):
        from compare.recall.catalog_search import recall_hot_spus_in_category

        hot = recall_hot_spus_in_category(anchor_category, per_path_limit)
        if hot:
            path_hits['hot_fallback'] = hot
            fused = fuse_recall_paths(
                path_hits,
                weights={**PATH_WEIGHTS, 'hot_fallback': 0.4},
            )

    label = 'multi_path' if len(path_hits) > 1 else 'vector'
    logger.info(
        'multi_path recall: paths=%s fused=%d',
        list(path_hits.keys()),
        len(fused),
    )
    return fused, label
