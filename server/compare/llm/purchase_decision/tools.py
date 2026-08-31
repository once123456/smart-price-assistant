"""购买决策 Agent 提交工具。"""
import json
from typing import Any, Dict, Optional

from compare.llm.text_utils import clean_llm_text_line, coerce_string_list

PURCHASE_DECISION_TOOL_SCHEMAS = [
    {
        'type': 'function',
        'function': {
            'name': 'submit_purchase_decision',
            'description': '提交最终购买决策（必须调用一次）',
            'parameters': {
                'type': 'object',
                'properties': {
                    'decision': {
                        'type': 'string',
                        'enum': ['buy_now', 'wait', 'switch_platform'],
                    },
                    'recommended_platform': {'type': 'string'},
                    'summary': {'type': 'string'},
                    'why': {'type': 'array', 'items': {'type': 'string'}},
                    'steps': {
                        'type': 'array',
                        'items': {
                            'type': 'object',
                            'properties': {
                                'order': {'type': 'integer'},
                                'title': {'type': 'string'},
                                'detail': {'type': 'string'},
                            },
                            'required': ['order', 'title', 'detail'],
                        },
                    },
                    'warnings': {'type': 'array', 'items': {'type': 'string'}},
                },
                'required': [
                    'decision', 'recommended_platform', 'summary', 'why', 'steps',
                ],
                'additionalProperties': False,
            },
        },
    },
]


class PurchaseDecisionContext:
    def __init__(self):
        self.purchase_decision: Optional[dict] = None


def make_purchase_decision_executor(ctx: PurchaseDecisionContext):
    def execute(name: str, args: dict) -> str:
        if name == 'submit_purchase_decision':
            ctx.purchase_decision = args
            out: Dict[str, Any] = {'ok': True}
        else:
            out = {'error': f'unknown tool: {name}'}
        return json.dumps(out, ensure_ascii=False)

    return execute


def normalize_purchase_decision(raw: Optional[dict]) -> Optional[dict]:
    if not raw or not isinstance(raw, dict):
        return None
    decision = raw.get('decision') or 'buy_now'
    if decision not in ('buy_now', 'wait', 'switch_platform'):
        decision = 'buy_now'
    steps = []
    for i, s in enumerate(raw.get('steps') or []):
        if not isinstance(s, dict):
            continue
        steps.append({
            'order': int(s.get('order') or i + 1),
            'title': str(s.get('title') or '')[:60],
            'detail': str(s.get('detail') or '')[:300],
        })
    return {
        'decision': decision,
        'recommended_platform': str(raw.get('recommended_platform') or 'jd')[:32],
        'summary': clean_llm_text_line(raw.get('summary'), max_len=200),
        'why': coerce_string_list(raw.get('why'), max_items=5, max_len=200),
        'steps': steps[:5],
        'warnings': coerce_string_list(raw.get('warnings'), max_items=3, max_len=200),
    }
