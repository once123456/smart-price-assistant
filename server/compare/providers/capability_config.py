"""各能力 Provider 选择（环境变量热插拔，无需改业务代码）。"""
from __future__ import annotations

import os

from django.conf import settings


def _env(name: str, default: str = '') -> str:
    return os.environ.get(name, default).strip().lower()


def provider_mode(capability: str, default: str = '') -> str:
    """
    读取 {CAPABILITY}_PROVIDER，例如 NL_PARSER_PROVIDER、VISION_PROVIDER。
    未设置时返回 default。
    """
    key = f'{capability.upper()}_PROVIDER'
    return _env(key) or default


def provider_http_url(capability: str) -> str:
    """读取 {CAPABILITY}_HTTP_URL。"""
    key = f'{capability.upper()}_HTTP_URL'
    return os.environ.get(key, '').strip()


def provider_http_timeout(capability: str, default: int = 60) -> int:
    key = f'{capability.upper()}_HTTP_TIMEOUT'
    raw = os.environ.get(key, '').strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def llm_enabled() -> bool:
    if not getattr(settings, 'USE_REAL_LLM', False):
        return False
    from compare.llm.config import is_llm_configured

    return is_llm_configured()
