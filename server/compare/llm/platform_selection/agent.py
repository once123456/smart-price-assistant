"""平台选择 Agent。"""
import json
import logging

from compare.llm.client import chat_with_tools
from compare.llm.platform_selection.prompts import (
    PLATFORM_SELECTION_SYSTEM,
    PLATFORM_SELECTION_USER,
)
from compare.llm.platform_selection.tools import (
    PLATFORM_DECISION_TOOL_SCHEMAS,
    PlatformDecisionContext,
    make_platform_decision_executor,
    normalize_platform_decision,
)

logger = logging.getLogger(__name__)


def run_platform_selection_agent(context: dict) -> dict | None:
    ctx = PlatformDecisionContext()
    llm_input = {
        'task': context.get('task'),
        'user_state': context.get('user_state'),
        'time_context': context.get('time_context'),
        'platform_offers': context.get('platform_offers_for_llm') or context.get('platform_offers'),
        'promotion_highlights': context.get('promotion_highlights') or [],
        'best_offer_summary': context.get('best_offer_summary'),
        'recall_stats': context.get('recall_stats'),
    }
    messages = [
        {'role': 'system', 'content': PLATFORM_SELECTION_SYSTEM},
        {
            'role': 'user',
            'content': PLATFORM_SELECTION_USER.format(
                context_json=json.dumps(llm_input, ensure_ascii=False),
            ),
        },
    ]
    chat_with_tools(
        messages,
        PLATFORM_DECISION_TOOL_SCHEMAS,
        make_platform_decision_executor(ctx),
        max_rounds=1,
    )
    result = normalize_platform_decision(ctx.platform_decision)
    if not result:
        logger.warning('platform selection agent empty output')
    return result
