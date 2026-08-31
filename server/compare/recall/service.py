"""
比价列表流水线（recall 层）：

  Intake（外部）→ RecognitionTask 只读
  ① engine.recall_queryset_for_task
  ② mapper.spu_skus_to_product_items
  ③ get_recommend_ranker().rerank（compare/rerank）— 仅 products 且非 skipRerank
  ④ filters / sort

文档：docs/RECALL_LAYER.md
"""
import logging
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

from django.conf import settings

from compare.providers.registry import get_recommend_ranker

logger = logging.getLogger(__name__)
from compare.recall.mapper import (
    apply_card_action,
    apply_filters,
    apply_sort,
    calc_list_stats,
    card_id_from_body,
    is_recommend_sort,
    spu_skus_to_flat_product_items,
    sort_key_from_client,
    sort_order_from_body,
    apply_sort_order_to_list,
)
from compare.models import RecognitionTask
from compare.recall.list_cache import (
    get_cached_platform_ai,
    get_cached_ranked_list,
    get_cached_recall_items,
    list_cache_key,
    platform_ai_cache_key,
    recall_cache_key,
    set_cached_platform_ai,
    set_cached_ranked_list,
    set_cached_recall_items,
)
from compare.orchestration.effective_query import supplement_from_body
from compare.recall.engine import (
    get_last_recall_meta,
    recall_backend_name,
    recall_queryset_for_task,
)
from compare.recall.platform_summary import build_platform_summary
from compare.filters.product_filters import (
    apply_adapter_post_filters,
    extract_adapter_meta,
    filter_by_platforms,
)
from compare.recall.mapper import normalize_platform_key


def _platform_keys_from_body(body: dict) -> list[str]:
    """解析请求体中的平台 key 列表（支持 platforms 数组或单个 platform）。"""
    raw = body.get('platforms')
    keys: list[str] = []
    if isinstance(raw, list):
        keys.extend(normalize_platform_key(str(p)) for p in raw if str(p).strip())
    single = (body.get('platform') or '').strip()
    if single:
        keys.append(normalize_platform_key(single))
    flt = body.get('filters') or {}
    include = flt.get('platformInclude') or flt.get('platform_include')
    if isinstance(include, list):
        keys.extend(normalize_platform_key(str(p)) for p in include if str(p).strip())
    elif isinstance(include, str) and include.strip():
        keys.append(normalize_platform_key(include))
    seen: set[str] = set()
    out: list[str] = []
    for k in keys:
        if k and k not in seen:
            seen.add(k)
            out.append(k)
    return out


def _trigger_recall_from_body(body: dict) -> bool:
    if body.get('triggerRecall') is True:
        return True
    sup = body.get('supplementJson') or body.get('supplement_json') or {}
    if isinstance(sup, dict) and (
        sup.get('recallExpansion') or sup.get('keywords') or sup.get('preferences')
    ):
        return True
    tags = body.get('nlTags') or body.get('nl_tags') or []
    if isinstance(tags, list):
        for tag in tags:
            if tag.get('type') in ('soft_preference', 'attribute_recall'):
                return True
    return False


def _rerank_context(task: RecognitionTask | None, body: dict) -> dict:
    filters = dict(body.get('filters') or {})
    platform_keys = _platform_keys_from_body(body)
    if platform_keys:
        filters['platformInclude'] = platform_keys
    supplement = supplement_from_body(body, task)
    return {
        'task_id': body.get('taskId') or '',
        'query_item': (task.query_item_json if task else None) or {},
        'attributes': (task.attributes if task else None) or {},
        'supplement_json': supplement,
        'filters': filters,
        'trigger_recall': _trigger_recall_from_body(body),
    }


def _should_rerank(body: dict) -> bool:
    if body.get('skipRerank'):
        return False
    return True


def _recommend_rerank(
    items: list,
    *,
    task_id: str = '',
    query_item: dict = None,
    attributes: dict = None,
    filters: dict = None,
    supplement_json: dict = None,
) -> tuple:
    if not items:
        return items, None
    ranker = get_recommend_ranker()
    context = {
        'taskId': task_id,
        'query_item': query_item or {},
        'attributes': attributes or {},
        'filters': filters or {},
        'supplement_json': supplement_json or {},
    }
    ranked = ranker.rerank(items, context)
    return ranked, context.get('_rerank_meta')


def recall_flat_items(
    task_id: str,
    *,
    task_version: int = 1,
    card_id: str | None = None,
    use_cache: bool = True,
    supplement_json: dict | None = None,
    trigger_recall: bool = False,
) -> tuple[list, str]:
    """Recall + 扁平化；可选 card_action；带短时缓存。"""
    cache_key = (
        recall_cache_key(
            task_id,
            task_version=task_version,
            card_id=card_id or '',
            supplement_json=supplement_json,
            trigger_recall=trigger_recall,
        )
        if use_cache
        else None
    )
    if cache_key:
        cached = get_cached_recall_items(cache_key)
        if cached is not None:
            return cached

    hits, recall_label = recall_queryset_for_task(
        task_id,
        supplement=supplement_json,
        trigger_recall=trigger_recall,
    )
    items = spu_skus_to_flat_product_items(hits)
    if card_id:
        items = apply_card_action(items, card_id)

    if cache_key:
        set_cached_recall_items(cache_key, items, recall_label)
    return items, recall_label


def _apply_platform_enrichment(payload: dict, enriched: dict) -> None:
    payload['aiDecision'] = enriched.get('aiDecision')
    payload['bestOfferSummary'] = enriched.get('bestOfferSummary')
    ai = enriched.get('aiDecision') or {}
    if ai.get('summary'):
        rec_pk = ai.get('recommended_platform')
        for p in payload.get('platforms', []):
            if p.get('platformKey') == rec_pk:
                p['recommendReason'] = ai['summary']


def _finalize_platform_recommendation(payload: dict, commerce_best_platform: str) -> None:
    """以 commerce 比价结果为推荐平台，并调整列表顺序与 AI 字段一致。"""
    from compare.recall.platform_summary import reorder_platforms

    best_pk = (commerce_best_platform or '').strip()
    if not best_pk:
        best_pk = (payload.get('recommendedPlatformKey') or '').strip()

    ai = dict(payload.get('aiDecision') or {})
    if best_pk and ai.get('recommended_platform') and ai.get('recommended_platform') != best_pk:
        logger.info(
            'platform AI recommended %s overridden by commerce best %s',
            ai.get('recommended_platform'),
            best_pk,
        )
        ai['recommended_platform'] = best_pk
        payload['aiDecision'] = ai

    if best_pk:
        payload['recommendedPlatformKey'] = best_pk
        payload['platforms'] = reorder_platforms(payload.get('platforms') or [], best_pk)
        summary = (ai.get('summary') or '').strip()
        if summary:
            for p in payload['platforms']:
                if p.get('platformKey') == best_pk:
                    p['recommendReason'] = summary
                    break


def _platform_llm_enrich_with_timeout(
    task_id: str,
    items: list,
    recall_stats: list,
    device_id: str,
    *,
    timeout_sec: float,
    offers=None,
    summary=None,
) -> dict | None:
    from compare.providers.platform_selection_agent import LlmPlatformSelectionProvider

    provider = LlmPlatformSelectionProvider()
    with ThreadPoolExecutor(max_workers=1) as ex:
        fut = ex.submit(
            provider.enrich_summary,
            task_id,
            items,
            recall_stats,
            device_id,
            offers=offers,
            summary=summary,
        )
        try:
            return fut.result(timeout=timeout_sec)
        except FuturesTimeoutError:
            logger.warning(
                'platform LLM enrich timeout after %.1fs (taskId=%s)',
                timeout_sec,
                task_id,
            )
            return None


def fetch_platform_summary(task_id: str, device_id: str = '') -> dict:
    """平台总结层：recall + 统计 + 跨平台优惠比较 + AI 说明。"""
    from compare.commerce.offer_comparator import (
        build_rule_platform_ai_decision,
        compare_task_platforms,
    )
    from compare.commerce.user_state_resolver import resolve_user_state
    from compare.llm.config import is_llm_configured
    from compare.utils.timing import log_step

    task = RecognitionTask.objects.filter(task_id=task_id).first()
    task_version = (task.version if task else None) or 1
    items, _ = recall_flat_items(
        task_id,
        task_version=task_version,
        card_id='lowest_price',
        use_cache=True,
    )
    from compare.commerce.promotion_bootstrap import (
        bootstrap_promotions_for_task,
        invalidate_platform_ai_for_task,
    )

    promo_boot = bootstrap_promotions_for_task(items, device_id, task_id=task_id)
    if promo_boot.get('seeded') or promo_boot.get('claimed'):
        invalidate_platform_ai_for_task(task_id, device_id)

    user_state = resolve_user_state(device_id)  # 须在 auto-claim 之后读取领券状态
    offers, offer_summary = compare_task_platforms(items, user_state)
    offer_by_platform = {o.platform_key: o for o in offers}

    payload = build_platform_summary(task_id, items, platform_offers=offer_by_platform)
    recall_stats = [
        {
            'platformKey': p.get('platformKey'),
            'recallCount': p.get('recallCount'),
            'minPrice': p.get('minPrice'),
            'rank': p.get('rank'),
        }
        for p in payload.get('platforms', [])
    ]

    ai_cache_key = platform_ai_cache_key(
        task_id, task_version=task_version, device_id=device_id,
    )
    cached_ai = get_cached_platform_ai(ai_cache_key)
    if cached_ai is not None:
        _apply_platform_enrichment(payload, cached_ai)
        _finalize_platform_recommendation(payload, offer_summary.recommended_platform)
        log_step('platform_llm_enrich', task_id=task_id, elapsed_ms=0)
    else:
        rule_enriched = {
            'aiDecision': build_rule_platform_ai_decision(offer_summary, offers),
            'bestOfferSummary': offer_summary.to_dict(),
        }
        _apply_platform_enrichment(payload, rule_enriched)

        llm_timeout = float(getattr(settings, 'PLATFORM_SUMMARY_LLM_TIMEOUT', 8))
        enriched = rule_enriched
        t_llm = time.perf_counter()
        if is_llm_configured() and llm_timeout > 0:
            try:
                llm_result = _platform_llm_enrich_with_timeout(
                    task_id,
                    items,
                    recall_stats,
                    device_id,
                    timeout_sec=llm_timeout,
                    offers=offers,
                    summary=offer_summary,
                )
                if llm_result:
                    enriched = llm_result
                    _apply_platform_enrichment(payload, enriched)
            except Exception as exc:
                logger.warning('platform AI enrich failed: %s', exc)
        log_step(
            'platform_llm_enrich',
            task_id=task_id,
            elapsed_ms=(time.perf_counter() - t_llm) * 1000,
        )
        set_cached_platform_ai(ai_cache_key, enriched)

    _finalize_platform_recommendation(payload, offer_summary.recommended_platform)

    payload['platformOffers'] = [o.to_dict() for o in offers]

    recall_meta = get_last_recall_meta()
    payload['_meta'] = {
        'taskVersion': task_version,
        'recallBackend': recall_backend_name(),
        'recallStatus': recall_meta.get('recallStatus', ''),
    }
    return payload


def list_ranked_products(body: dict, *, use_cache: bool = True) -> tuple:
    task_id = body['taskId']
    task = RecognitionTask.objects.filter(task_id=task_id).first()
    task_version = (task.version if task else None) or 1

    cache_key = list_cache_key(body, task_version=task_version) if use_cache else None
    if cache_key:
        cached = get_cached_ranked_list(cache_key)
        if cached is not None:
            return cached

    ctx = _rerank_context(task, body)
    filters = ctx['filters']
    client_sort = (body.get('sort') or 'recommend').strip()
    sort_by = (body.get('sortBy') or sort_key_from_client(client_sort)).strip()
    sort_order = sort_order_from_body(body)
    card_id = card_id_from_body(body)
    platform_keys = _platform_keys_from_body(body)

    supplement_json = ctx.get('supplement_json') or {}
    trigger_recall = ctx.get('trigger_recall', False)

    items, recall_label = recall_flat_items(
        task_id,
        task_version=task_version,
        card_id=card_id,
        use_cache=True,
        supplement_json=supplement_json,
        trigger_recall=trigger_recall,
    )

    if platform_keys:
        items = filter_by_platforms(items, platform_keys)

    rerank_meta = None
    if _should_rerank(body):
        items, rerank_meta = _recommend_rerank(
            items,
            task_id=ctx['task_id'],
            query_item=ctx['query_item'],
            attributes=ctx['attributes'],
            filters=filters,
            supplement_json=supplement_json,
        )

    if rerank_meta is None:
        items = apply_filters(items, filters)
        if is_recommend_sort(sort_by, client_sort):
            items = apply_sort_order_to_list(items, sort_order)
        else:
            items = apply_sort(items, sort_by, sort_order)
    else:
        items = apply_adapter_post_filters(items, extract_adapter_meta(filters))
        if is_recommend_sort(sort_by, client_sort):
            items = apply_sort_order_to_list(items, sort_order)
        else:
            items = apply_sort(items, sort_by, sort_order)

    if cache_key:
        set_cached_ranked_list(cache_key, items, recall_label, rerank_meta)

    return items, recall_label, rerank_meta


def fetch_products(body: dict) -> dict:
    task_id = body['taskId']
    page = max(1, int(body.get('page') or 1))
    page_size = max(1, min(50, int(body.get('pageSize') or 10)))

    items, recall_label, rerank_meta = list_ranked_products(body)

    for i, it in enumerate(items):
        it['rank'] = i + 1

    total = len(items)
    start = (page - 1) * page_size
    page_items = items[start : start + page_size]
    stats = calc_list_stats(items)

    payload = {
        'taskId': task_id,
        'searchKey': recall_label,
        'items': page_items,
        'stats': stats,
        'total': total,
        'page': page,
        'hasMore': start + page_size < total,
    }

    task = RecognitionTask.objects.filter(task_id=task_id).first()
    task_version = (task.version if task else None) or 1
    cache_key = list_cache_key(body, task_version=task_version)
    recall_meta = get_last_recall_meta()

    meta = payload.get('_meta') if isinstance(payload.get('_meta'), dict) else {}
    meta.update({
        'taskVersion': task_version,
        'recallBackend': recall_backend_name(),
        'recallLabel': recall_label,
        'recallStatus': recall_meta.get('recallStatus', ''),
        'cacheKey': cache_key,
        'requestSort': (body.get('sort') or '').strip(),
        'requestSortBy': (body.get('sortBy') or '').strip(),
        'requestSortOrder': (body.get('sortOrder') or body.get('sortDir') or '').strip(),
        'requestFilters': body.get('filters') or {},
        'requestPlatform': (body.get('platform') or '').strip(),
    })
    if recall_meta.get('query_mode'):
        meta['recallQueryMode'] = recall_meta['query_mode']
    if recall_meta.get('gallery_hits') is not None:
        meta['galleryHits'] = recall_meta['gallery_hits']
    if recall_meta.get('db_hits') is not None:
        meta['dbHits'] = recall_meta['db_hits']
    if recall_meta.get('ann_backend'):
        meta['annBackend'] = recall_meta['ann_backend']
    if rerank_meta:
        meta.update({
            'rerankProvider': rerank_meta.get('rerankProvider'),
            'rerankVersion': rerank_meta.get('rerankVersion'),
            'rerankLatencyMs': rerank_meta.get('latencyMs'),
        })
    payload['_meta'] = meta
    return payload
