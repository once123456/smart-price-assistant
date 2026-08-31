"""平台选择 Agent 提交工具。"""
import json
from typing import Optional

from compare.llm.text_utils import clean_llm_text_line, coerce_string_list

PLATFORM_DECISION_TOOL_SCHEMAS = [
    {
        'type': 'function',
        'function': {
            'name': 'submit_platform_decision',
            'description': '提交平台选择说明（必须调用一次）',
            'parameters': {
                'type': 'object',
                'properties': {
                    'recommended_platform': {'type': 'string'},
                    'summary': {'type': 'string'},
                    'why': {'type': 'array', 'items': {'type': 'string'}},
                    'warnings': {'type': 'array', 'items': {'type': 'string'}},
                },
                'required': ['recommended_platform', 'summary', 'why'],
                'additionalProperties': False,
            },
        },
    },
]


class PlatformDecisionContext:
    def __init__(self):
        self.platform_decision: Optional[dict] = None


def make_platform_decision_executor(ctx: PlatformDecisionContext):
    def execute(name: str, args: dict) -> str:
        if name == 'submit_platform_decision':
            ctx.platform_decision = args
            out = {'ok': True}
        else:
            out = {'error': f'unknown tool: {name}'}
        return json.dumps(out, ensure_ascii=False)

    return execute


def normalize_platform_decision(raw: Optional[dict]) -> Optional[dict]:
    if not raw or not isinstance(raw, dict):
        return None
    return {
        'recommended_platform': str(raw.get('recommended_platform') or '')[:32],
        'summary': clean_llm_text_line(raw.get('summary'), max_len=200),
        'why': coerce_string_list(raw.get('why'), max_items=5, max_len=200),
        'warnings': coerce_string_list(raw.get('warnings'), max_items=3, max_len=200),
    }
