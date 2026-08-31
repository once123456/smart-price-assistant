"""火山方舟豆包视觉 Chat Completions 客户端。"""
import base64
import logging
import mimetypes
from pathlib import Path

import requests

from compare.intake.llm_rec.config import (
    DOUBAO_API_KEY,
    DOUBAO_BASE_URL,
    DOUBAO_TIMEOUT,
    DOUBAO_VISION_MODEL,
    is_doubao_configured,
)
from compare.intake.llm_rec.parser import parse_recognition_json
from compare.intake.llm_rec.prompt import SYSTEM_PROMPT, USER_PROMPT

logger = logging.getLogger(__name__)


class DoubaoVisionError(Exception):
    pass


def _guess_mime(path: Path) -> str:
    mime, _ = mimetypes.guess_type(str(path))
    return mime or 'image/jpeg'


def _guess_mime_from_filename(filename: str) -> str:
    mime, _ = mimetypes.guess_type(filename)
    return mime or 'image/jpeg'


def _bytes_to_data_url(raw: bytes, mime: str) -> str:
    b64 = base64.standard_b64encode(raw).decode('ascii')
    return f'data:{mime};base64,{b64}'


def image_path_to_data_url(path: str) -> str:
    file_path = Path(path)
    if not file_path.is_file():
        raise DoubaoVisionError(f'图片文件不存在: {path}')
    raw = file_path.read_bytes()
    mime = _guess_mime(file_path)
    return _bytes_to_data_url(raw, mime)


def _chat_vision_with_data_url(data_url: str) -> dict:
    if not is_doubao_configured():
        raise DoubaoVisionError(
            '豆包识图未配置：请在 intake/llm_rec/.env 设置 DOUBAO_API_KEY 与 DOUBAO_VISION_MODEL',
        )

    url = f'{DOUBAO_BASE_URL}/chat/completions'
    headers = {
        'Authorization': f'Bearer {DOUBAO_API_KEY}',
        'Content-Type': 'application/json',
    }
    payload = {
        'model': DOUBAO_VISION_MODEL,
        'messages': [
            {'role': 'system', 'content': SYSTEM_PROMPT},
            {
                'role': 'user',
                'content': [
                    {'type': 'text', 'text': USER_PROMPT},
                    {'type': 'image_url', 'image_url': {'url': data_url}},
                ],
            },
        ],
        'temperature': 0.2,
    }

    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=DOUBAO_TIMEOUT)
        resp.raise_for_status()
        body = resp.json()
    except requests.RequestException as exc:
        logger.warning('Doubao vision request failed: %s', exc)
        raise DoubaoVisionError(str(exc)) from exc

    choices = body.get('choices') or []
    if not choices:
        raise DoubaoVisionError('豆包 API 未返回 choices')
    message = choices[0].get('message') or {}
    content = message.get('content')
    if not isinstance(content, str) or not content.strip():
        raise DoubaoVisionError('豆包 API 返回内容为空')

    return parse_recognition_json(content)


def chat_vision_recognize_bytes(raw: bytes, filename: str = 'image.jpg') -> dict:
    """从内存图片字节调用豆包视觉模型，返回解析后的属性 dict。"""
    if not raw:
        raise DoubaoVisionError('图片数据为空')
    mime = _guess_mime_from_filename(filename)
    data_url = _bytes_to_data_url(raw, mime)
    return _chat_vision_with_data_url(data_url)


def chat_vision_recognize(image_path: str) -> dict:
    """调用豆包视觉模型，返回解析后的属性 dict。"""
    return _chat_vision_with_data_url(image_path_to_data_url(image_path))
