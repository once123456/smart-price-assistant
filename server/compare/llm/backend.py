"""OpenAI 兼容 LLM 后端配置（热插拔：改环境变量即可换 API/模型）。"""
from __future__ import annotations

import os
from dataclasses import dataclass

_PLACEHOLDER_KEYS = frozenset({
    '',
    'your-deepseek-api-key-here',
    'your-doubao-api-key-here',
})


@dataclass(frozen=True)
class OpenAiCompatBackend:
    """任意 OpenAI Chat Completions 兼容端点（DeepSeek / 通义 / 自建代理等）。"""

    name: str
    api_key: str
    base_url: str
    model: str
    timeout: int = 60
    max_tool_rounds: int = 5

    @property
    def chat_completions_url(self) -> str:
        return f'{self.base_url.rstrip("/")}/v1/chat/completions'

    def is_configured(self) -> bool:
        return bool(self.api_key) and self.api_key not in _PLACEHOLDER_KEYS and bool(self.model)


def _env(name: str, default: str = '') -> str:
    return os.environ.get(name, default).strip()


def load_openai_compat_backend(
    *,
    name: str = 'openai_compat',
    key_prefix: str = 'LLM',
    fallback_prefix: str = 'DEEPSEEK',
    default_base_url: str = 'https://api.deepseek.com',
    default_model: str = 'deepseek-chat',
) -> OpenAiCompatBackend:
    """
    读取 LLM_*；未设置时回退 DEEPSEEK_*（兼容现有配置）。

    换模型示例（compare/llm/.env）：
      LLM_API_KEY=sk-...
      LLM_BASE_URL=https://api.deepseek.com
      LLM_MODEL=deepseek-chat
    """
    api_key = _env(f'{key_prefix}_API_KEY') or _env(f'{fallback_prefix}_API_KEY')
    base_url = (
        _env(f'{key_prefix}_BASE_URL')
        or _env(f'{fallback_prefix}_BASE_URL')
        or default_base_url
    ).rstrip('/')
    model = (
        _env(f'{key_prefix}_MODEL')
        or _env(f'{fallback_prefix}_MODEL')
        or default_model
    )
    timeout_raw = _env(f'{key_prefix}_TIMEOUT') or _env(f'{fallback_prefix}_TIMEOUT') or '60'
    rounds_raw = _env('LLM_MAX_TOOL_ROUNDS') or '5'
    return OpenAiCompatBackend(
        name=name,
        api_key=api_key,
        base_url=base_url,
        model=model,
        timeout=int(timeout_raw),
        max_tool_rounds=int(rounds_raw),
    )


_DEFAULT_BACKEND: OpenAiCompatBackend | None = None


def get_default_llm_backend() -> OpenAiCompatBackend:
    global _DEFAULT_BACKEND
    if _DEFAULT_BACKEND is None:
        _DEFAULT_BACKEND = load_openai_compat_backend()
    return _DEFAULT_BACKEND


def reload_llm_backend() -> OpenAiCompatBackend:
    """测试或热重载配置时调用。"""
    global _DEFAULT_BACKEND
    _DEFAULT_BACKEND = load_openai_compat_backend()
    return _DEFAULT_BACKEND
