"""比价列表自然语言解析 Agent（list_refine）。"""
import json
import logging
from typing import Any, Dict, Optional

from compare.llm.client import chat_with_tools, last_assistant_text
from compare.llm.nl_query.prompts import (
    LIST_REFINE_USER_TEMPLATE,
    NL_QUERY_SYSTEM,
)
from compare.llm.nl_query.schemas import SCENE_LIST_REFINE
from compare.llm.nl_query.session import (
    load_session,
    persist_session,
    rebuild_state_from_tags,
)
from compare.llm.nl_query.tools import NL_TOOL_SCHEMAS, NlToolState, make_nl_tool_executor
from compare.models import RecognitionTask

logger = logging.getLogger(__name__)


def _load_task_context(task_id: Optional[str]) -> Dict[str, Any]:
    if not task_id:
        return {
            'attributes': {},
            'search_key': '',
            'query_item': {},
            'supplement': {},
            'tags': [],
        }
    task = RecognitionTask.objects.filter(task_id=task_id).first()
    if not task:
        return {
            'attributes': {},
            'search_key': '',
            'query_item': {},
            'supplement': {},
            'tags': [],
        }
    session = load_session(task_id)
    return {
        'attributes': dict(task.attributes or {}),
        'search_key': task.search_key or '',
        'query_item': dict(task.query_item_json or {}),
        'supplement': session.get('supplementJson') or {},
        'tags': session.get('tags') or [],
    }


def run_nl_query_agent(
    query: str,
    scene: str,
    task_id: Optional[str] = None,
    *,
    existing_tags: Optional[list] = None,
    existing_supplement: Optional[dict] = None,
) -> Dict[str, Any]:
    """
    返回 list_refine 扩展契约:
      filters, sortBy, interpretation, intent, tag, tags,
      supplementJson, preferences, recallExpansion, triggerRecall
    """
    if scene != SCENE_LIST_REFINE:
        raise ValueError(f'unsupported NL scene: {scene}')

    ctx = _load_task_context(task_id)
    base_tags = list(existing_tags if existing_tags is not None else ctx['tags'])
    if existing_supplement is not None:
        base_supplement = dict(existing_supplement)
    else:
        base_supplement = dict(rebuild_state_from_tags(base_tags).get('supplementJson') or {})

    attrs_json = json.dumps(ctx['attributes'], ensure_ascii=False)
    qi_json = json.dumps(ctx['query_item'], ensure_ascii=False)
    sup_json = json.dumps(base_supplement, ensure_ascii=False)
    tags_json = json.dumps(base_tags, ensure_ascii=False)

    user_content = LIST_REFINE_USER_TEMPLATE.format(
        attributes_json=attrs_json,
        search_key=ctx['search_key'] or '（无）',
        query_item_json=qi_json,
        supplement_json=sup_json,
        tags_json=tags_json,
        query=query.strip(),
    )

    state = NlToolState(existing_tags=base_tags)
    messages = [
        {'role': 'system', 'content': NL_QUERY_SYSTEM},
        {'role': 'user', 'content': user_content},
    ]

    chat_with_tools(
        messages,
        NL_TOOL_SCHEMAS,
        make_nl_tool_executor(state),
    )
    interpretation = last_assistant_text(messages) or query.strip()

    rebuilt = rebuild_state_from_tags(state.tags)
    merged_filters = {**rebuilt.get('filters', {}), **state.filters}
    supplement = dict(rebuilt.get('supplementJson') or {})

    intent = state.resolve_intent()
    tag = state.tags[-1] if state.tags else None

    result: Dict[str, Any] = {
        'filters': merged_filters,
        'sortBy': state.sort_by,
        'interpretation': interpretation,
        'intent': intent,
        'tag': tag,
        'tags': state.tags,
        'supplementJson': supplement,
        'preferences': supplement.get('preferences') or {},
        'recallExpansion': supplement.get('recallExpansion') or {},
        'triggerRecall': rebuilt.get('triggerRecall', False),
        'updates': {},
        'persisted': False,
    }

    if task_id:
        result['persisted'] = persist_session(
            task_id,
            tags=state.tags,
            supplement=supplement,
        )

    return result
