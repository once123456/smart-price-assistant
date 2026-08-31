"""DeepSeek OpenAI 兼容 Chat Completions + 工具调用循环。"""
import json
import logging
from typing import Any, Callable, Dict, List, Optional

import requests

from compare.llm.backend import OpenAiCompatBackend, get_default_llm_backend

logger = logging.getLogger(__name__)


class LlmClientError(Exception):
    pass


def chat_with_tools(
    messages: List[dict],
    tools: List[dict],
    tool_executor: Callable[[str, dict], str],
    max_rounds: Optional[int] = None,
    backend: Optional[OpenAiCompatBackend] = None,
) -> List[dict]:
    """
    执行多轮 tool 调用，返回完整 messages（含 assistant / tool）。
    tool_executor(name, arguments_dict) -> JSON 字符串结果。
    """
    llm = backend or get_default_llm_backend()
    if not llm.is_configured():
        raise LlmClientError('LLM API Key 未配置（设置 LLM_API_KEY 或 DEEPSEEK_API_KEY）')

    rounds = max_rounds if max_rounds is not None else llm.max_tool_rounds
    url = llm.chat_completions_url
    headers = {
        'Authorization': f'Bearer {llm.api_key}',
        'Content-Type': 'application/json',
    }

    working = list(messages)
    for _ in range(rounds):
        payload = {
            'model': llm.model,
            'messages': working,
            'tools': tools,
            'tool_choice': 'auto',
            'temperature': 0.2,
        }
        try:
            resp = requests.post(
                url, headers=headers, json=payload, timeout=llm.timeout,
            )
            resp.raise_for_status()
            data = resp.json()
        except requests.RequestException as exc:
            logger.warning('DeepSeek request failed: %s', exc)
            raise LlmClientError(str(exc)) from exc

        choice = (data.get('choices') or [{}])[0]
        msg = choice.get('message') or {}
        working.append(msg)

        tool_calls = msg.get('tool_calls') or []
        if not tool_calls:
            break

        for tc in tool_calls:
            fn = tc.get('function') or {}
            name = fn.get('name') or ''
            raw_args = fn.get('arguments') or '{}'
            try:
                args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            except json.JSONDecodeError:
                args = {}
            if not isinstance(args, dict):
                args = {}
            try:
                result = tool_executor(name, args)
            except Exception as exc:
                logger.warning('Tool %s failed: %s', name, exc)
                result = json.dumps({'error': str(exc)}, ensure_ascii=False)
            working.append({
                'role': 'tool',
                'tool_call_id': tc.get('id', ''),
                'content': result,
            })
    else:
        logger.warning('LLM tool loop reached max rounds %s', rounds)

    return working


def chat_completion(
    messages: List[dict],
    temperature: float = 0.3,
    backend: Optional[OpenAiCompatBackend] = None,
) -> str:
    """单次 Chat Completions，无 tools，返回 assistant 文本。"""
    llm = backend or get_default_llm_backend()
    if not llm.is_configured():
        raise LlmClientError('LLM API Key 未配置（设置 LLM_API_KEY 或 DEEPSEEK_API_KEY）')

    url = llm.chat_completions_url
    headers = {
        'Authorization': f'Bearer {llm.api_key}',
        'Content-Type': 'application/json',
    }
    payload = {
        'model': llm.model,
        'messages': messages,
        'temperature': temperature,
    }
    try:
        resp = requests.post(
            url, headers=headers, json=payload, timeout=llm.timeout,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        logger.warning('DeepSeek request failed: %s', exc)
        raise LlmClientError(str(exc)) from exc

    choice = (data.get('choices') or [{}])[0]
    msg = choice.get('message') or {}
    content = msg.get('content')
    if isinstance(content, str) and content.strip():
        return content.strip()
    return ''


def last_assistant_text(messages: List[dict]) -> str:
    for msg in reversed(messages):
        if msg.get('role') == 'assistant':
            content = msg.get('content')
            if isinstance(content, str) and content.strip():
                return content.strip()
    return ''
