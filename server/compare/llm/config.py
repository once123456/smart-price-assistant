"""LLM 运行时配置（从环境变量读取，支持 LLM_* 热插拔）。"""
from compare.llm.backend import get_default_llm_backend, load_openai_compat_backend
from compare.llm.env_loader import load_env_files

load_env_files()

_backend = load_openai_compat_backend()

# 兼容旧 import：DEEPSEEK_* 与 LLM 后端同源
DEEPSEEK_API_KEY = _backend.api_key
DEEPSEEK_BASE_URL = _backend.base_url
DEEPSEEK_MODEL = _backend.model
DEEPSEEK_TIMEOUT = _backend.timeout
LLM_MAX_TOOL_ROUNDS = _backend.max_tool_rounds


def is_llm_configured() -> bool:
    return get_default_llm_backend().is_configured()
