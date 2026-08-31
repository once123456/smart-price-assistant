"""购买决策 Agent。"""
import json
import logging
from typing import Optional

from compare.llm.client import chat_with_tools
from compare.llm.purchase_decision.prompts import (
    PURCHASE_DECISION_SYSTEM,
    PURCHASE_DECISION_USER,
)
from compare.llm.purchase_decision.tools import (
    PURCHASE_DECISION_TOOL_SCHEMAS,
    PurchaseDecisionContext,
    make_purchase_decision_executor,
    normalize_purchase_decision,
)

logger = logging.getLogger(__name__)


def run_purchase_decision_agent(context: dict) -> Optional[dict]:
    ctx = PurchaseDecisionContext()
    current = context.get('current_offer_for_llm') or context.get('current_offer') or {}
    item = context.get('item') or {}
    llm_input = {
        'task': context.get('task'),
        'current_offer': current,
        'best_offer_summary': context.get('best_offer_summary') or {},
        'promotion_highlights': context.get('promotion_highlights') or [],
        'item': {
            'id': item.get('id'),
            'title': item.get('title'),
            'price': item.get('price'),
            'platform': item.get('platform'),
            'shopType': item.get('shopType'),
            'spuId': item.get('spuId'),
        },
        'cross_platform_warnings': context.get('cross_platform_warnings') or [],
    }
    messages = [
        {'role': 'system', 'content': PURCHASE_DECISION_SYSTEM},
        {
            'role': 'user',
            'content': PURCHASE_DECISION_USER.format(
                context_json=json.dumps(llm_input, ensure_ascii=False),
            ),
        },
    ]
    chat_with_tools(
        messages,
        PURCHASE_DECISION_TOOL_SCHEMAS,
        make_purchase_decision_executor(ctx),
        max_rounds=1,
    )
    result = normalize_purchase_decision(ctx.purchase_decision)
    if result and current.get('platform_key'):
        result['recommended_platform'] = current['platform_key']
        result['decision'] = 'buy_now'
    if not result:
        logger.warning('purchase decision agent empty output')
    return result


def run_purchase_plan_agent(item: dict, trend: dict, task_id: str = '', product_id: str = '') -> list:
    """已废弃：请使用 orchestrator.run_purchase_decision_pipeline。"""
    from compare.commerce.orchestrator import assemble_purchase_context
    from compare.commerce.offer_comparator import build_rule_purchase_decision
    from compare.commerce.schemas import UnifiedPlatformOffer

    ctx = assemble_purchase_context(task_id, product_id or item.get('id', ''))
    decision = run_purchase_decision_agent(ctx)
    if decision:
        return [decision]
    co = ctx.get('current_offer') or {}
    if not co:
        return []
    current_offer = UnifiedPlatformOffer(
        platform_key=co['platform_key'],
        platform_label=co.get('platform_label', co['platform_key']),
        product_id=co.get('product_id', ''),
        list_price=co['list_price'],
        coupon_price=co.get('coupon_price'),
        final_reachable_price=co.get('final_reachable_price'),
        reachable=co.get('reachable', True),
        best_promotion_titles=co.get('best_promotion_titles', []),
        blocked_reasons=co.get('blocked_reasons', []),
        required_actions=co.get('required_actions', []),
        shop_name=co.get('shop_name', ''),
    )
    return [build_rule_purchase_decision(
        current_offer,
        ctx.get('item') or {},
        ctx.get('cross_platform_warnings') or [],
    )]
