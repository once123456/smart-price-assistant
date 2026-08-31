"""购买决策：缓存优先，编排器 + LLM/规则兜底。"""

from compare.models import PurchasePlanCache


def _cache_device_id(device_id: str) -> str:
    return (device_id or '').strip() or 'guest'


def fetch_purchase_plans(
    task_id: str,
    product_id: str,
    device_id: str = '',
    user_id: str = '',
) -> dict:
    from compare.commerce.orchestrator import run_purchase_decision_pipeline
    from compare.commerce.promotion_bootstrap import clear_purchase_plan_cache
    from compare.detail.product import resolve_detail_product_item
    from compare.providers.registry import _llm_enabled

    cache_device = _cache_device_id(device_id)
    item = resolve_detail_product_item(task_id, product_id) or {'id': product_id, 'spuId': ''}
    from compare.commerce.promotion_bootstrap import bootstrap_promotions_for_task

    promo_boot = bootstrap_promotions_for_task([item], device_id, task_id=task_id)
    if promo_boot.get('seeded') or promo_boot.get('claimed'):
        clear_purchase_plan_cache(product_id, device_id)

    cached = PurchasePlanCache.objects.filter(
        product_id=product_id,
        device_id=cache_device,
    ).first()
    if cached and cached.decision_json:
        decision = cached.decision_json.get('decision', {})
        summary_text = ' '.join([
            str(decision.get('summary') or ''),
            ' '.join(decision.get('why') or []),
        ])
        if promo_boot.get('seeded') and '暂无可用优惠券' in summary_text:
            clear_purchase_plan_cache(product_id, device_id)
        else:
            return {
                'productId': product_id,
                'source': cached.source,
                'bestOfferSummary': cached.decision_json.get('bestOfferSummary', {}),
                'currentOffer': cached.decision_json.get('currentOffer'),
                'decision': decision,
            }

    result = run_purchase_decision_pipeline(
        task_id,
        product_id,
        device_id=device_id,
        user_id=user_id,
        use_llm=_llm_enabled(),
    )

    if result.get('decision'):
        PurchasePlanCache.objects.update_or_create(
            product_id=str(product_id),
            device_id=cache_device,
            defaults={
                'decision_json': {
                    'bestOfferSummary': result.get('bestOfferSummary', {}),
                    'currentOffer': result.get('currentOffer'),
                    'decision': result.get('decision', {}),
                },
                'plans_json': [],
                'source': result.get('source', 'rule'),
            },
        )

    return result
