"""SPU 目录关键词 / 类目召回（供多路召回与首页复用）。"""
from __future__ import annotations

import re

from django.db.models import Q

from compare.models import ProductSKU, ProductSPU
from compare.recall.engine import RecallHit

_CJK_RE = re.compile(r'[\u4e00-\u9fff\u3400-\u4dbf]')


def _is_cjk_keyword(word: str) -> bool:
    return bool(_CJK_RE.search(word))


def _keyword_query_for_word(word: str) -> Q:
    """中文词优先搜 title_ch / 类目中文 / description_ch；英文词搜全字段。"""
    if _is_cjk_keyword(word):
        return (
            Q(title_ch__icontains=word)
            | Q(category_l1_ch__icontains=word)
            | Q(category_l2_ch__icontains=word)
            | Q(category_l3_ch__icontains=word)
            | Q(description_ch__icontains=word)
            | Q(title__icontains=word)
            | Q(brand__icontains=word)
        )
    return (
        Q(title__icontains=word)
        | Q(title_ch__icontains=word)
        | Q(brand__icontains=word)
        | Q(category_l1__icontains=word)
        | Q(category_l1_ch__icontains=word)
        | Q(category_l2__icontains=word)
        | Q(category_l2_ch__icontains=word)
        | Q(category_l3__icontains=word)
        | Q(category_l3_ch__icontains=word)
        | Q(description_ch__icontains=word)
    )


def recall_spus_by_keywords(
    keywords: list[str],
    limit: int,
    *,
    recall_source: str = 'keyword',
    base_score: float = 0.5,
) -> list[RecallHit]:
    qs = ProductSPU.objects.prefetch_related('skus').all()
    words = [w.strip() for w in keywords if w and len(str(w).strip()) >= 2]
    if not words:
        return []

    q = Q()
    for word in words:
        q |= _keyword_query_for_word(word)
    spus = list(qs.filter(q).distinct()[:limit]) if q else []

    hits: list[RecallHit] = []
    for spu in spus:
        skus = list(spu.skus.all())
        if not skus:
            continue
        hits.append(
            RecallHit(
                spu=spu,
                skus=skus,
                recall_score=base_score,
                recall_source=recall_source,
            ),
        )
    return hits


def recall_spus_by_category(
    categories: list[str],
    limit: int,
    *,
    recall_source: str = 'category',
    base_score: float = 0.45,
) -> list[RecallHit]:
    cats = [c.strip() for c in categories if c and str(c).strip()]
    if not cats:
        return []
    q = Q()
    for cat in cats:
        q |= (
            Q(category_l1__icontains=cat)
            | Q(category_l1_ch__icontains=cat)
            | Q(category_l2__icontains=cat)
            | Q(category_l2_ch__icontains=cat)
            | Q(category_l3__icontains=cat)
            | Q(category_l3_ch__icontains=cat)
        )
    spus = list(ProductSPU.objects.prefetch_related('skus').filter(q).distinct()[:limit])
    hits: list[RecallHit] = []
    for spu in spus:
        skus = list(spu.skus.all())
        if not skus:
            continue
        hits.append(
            RecallHit(
                spu=spu,
                skus=skus,
                recall_score=base_score,
                recall_source=recall_source,
            ),
        )
    return hits


def _spu_title_blob(spu: ProductSPU) -> str:
    return ' '.join(
        str(p).strip()
        for p in (spu.title, spu.title_ch, spu.description_ch)
        if p and str(p).strip()
    )


def _is_phone_bundle_earphone_title(title: str) -> bool:
    """手机标题赠品里带「蓝牙耳机」等，不算耳机商品。"""
    if '手机' not in title:
        return False
    idx_phone = title.find('手机')
    idx_ear = title.find('耳机')
    return idx_ear < 0 or idx_ear > idx_phone


def _spu_matches_category_internal(spu: ProductSPU, internal: str) -> bool:
    """类目规则召回后的相关性过滤，减少手机赠品 / 跨类误召。"""
    title = _spu_title_blob(spu)
    if not title:
        return False
    lower = title.lower()

    if internal == '耳机/音响':
        if '手机' in title or _is_phone_bundle_earphone_title(title):
            return False
        if any(x in title for x in ('U盘', '优盘', '移动硬盘', '内存卡')):
            return False
        markers = ('耳机', 'earphone', 'headphone', 'headset', 'earbuds', 'airpods', 'buds')
        return any(m in lower for m in markers)

    if internal == 'U盘/存储':
        return any(x in title for x in ('U盘', '优盘', '移动硬盘', '固态硬盘', '内存卡', 'SD卡', 'TF卡'))

    if internal == '手机':
        return '手机' in title and not _is_phone_bundle_earphone_title(title)

    return True


def recall_spus_by_category_rules(
    query_text: str,
    limit: int,
    *,
    anchor_l2: str = '',
    recall_source: str = 'category_rules',
    base_score: float = 0.52,
) -> list[RecallHit]:
    """
    按 product_categories.CATEGORY_RULES 对识图文本归类，
    再用规则关键词 / 类目名在 ProductSPU 标题等字段模糊匹配召回。
    """
    from compare.recall.product_categories import collect_category_rule_keywords

    internal, keywords, categories = collect_category_rule_keywords(
        query_text,
        anchor_l2=anchor_l2,
    )
    if not keywords and not categories:
        return []

    hits: list[RecallHit] = []
    seen: set[str] = set()

    def _accept(hit: RecallHit) -> bool:
        spu_id = hit.spu.spu_id
        if spu_id in seen:
            return False
        if internal not in ('名称缺失', '其他') and not _spu_matches_category_internal(hit.spu, internal):
            return False
        seen.add(spu_id)
        hits.append(hit)
        return True

    if keywords:
        for hit in recall_spus_by_keywords(
            keywords, limit * 3, recall_source=recall_source, base_score=base_score,
        ):
            if _accept(hit) and len(hits) >= limit:
                break

    if categories and len(hits) < limit:
        remain = limit - len(hits)
        for hit in recall_spus_by_category(
            categories,
            remain * 3,
            recall_source=recall_source,
            base_score=base_score - 0.02,
        ):
            if _accept(hit) and len(hits) >= limit:
                break

    return hits[:limit]


def recall_hot_spus_in_category(
    category: str,
    limit: int,
    *,
    recall_source: str = 'hot_fallback',
) -> list[RecallHit]:
    """类目内按 SKU 数量与最低价粗排的热门兜底。"""
    if not category or not str(category).strip():
        qs = ProductSPU.objects.prefetch_related('skus').all()[:limit]
    else:
        cat = str(category).strip()
        q = (
            Q(category_l2__icontains=cat)
            | Q(category_l2_ch__icontains=cat)
            | Q(category_l3__icontains=cat)
            | Q(category_l3_ch__icontains=cat)
        )
        qs = ProductSPU.objects.prefetch_related('skus').filter(q).distinct()[:limit]
    hits: list[RecallHit] = []
    for spu in qs:
        skus = sorted(spu.skus.all(), key=lambda s: (s.price or 0, s.id))[:10]
        if not skus:
            continue
        hits.append(
            RecallHit(
                spu=spu,
                skus=list(skus),
                recall_score=0.3,
                recall_source=recall_source,
            ),
        )
    return hits
