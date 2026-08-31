"""豆包视觉识图运行时配置。"""
import os

from compare.intake.llm_rec.env_loader import load_env_files

load_env_files()

DOUBAO_API_KEY = os.environ.get('DOUBAO_API_KEY', '').strip()
DOUBAO_BASE_URL = (
    os.environ.get('DOUBAO_BASE_URL', 'https://ark.cn-beijing.volces.com/api/v3')
    .rstrip('/')
)
DOUBAO_VISION_MODEL = os.environ.get('DOUBAO_VISION_MODEL', '').strip()
DOUBAO_TIMEOUT = int(os.environ.get('DOUBAO_TIMEOUT', '60'))

_PLACEHOLDER_KEYS = frozenset({
    '',
    'your-doubao-api-key-here',
    'your-deepseek-api-key-here',
})


def is_doubao_configured() -> bool:
    return bool(DOUBAO_API_KEY) and DOUBAO_API_KEY not in _PLACEHOLDER_KEYS and bool(DOUBAO_VISION_MODEL)
