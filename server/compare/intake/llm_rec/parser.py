"""解析豆包返回的 JSON 文本。"""
import json
import re


def strip_markdown_json(text: str) -> str:
    raw = (text or '').strip()
    if not raw:
        return raw
    fence = re.match(r'^```(?:json)?\s*\n?(.*?)\n?```\s*$', raw, re.DOTALL | re.IGNORECASE)
    if fence:
        return fence.group(1).strip()
    return raw


def parse_recognition_json(text: str) -> dict:
    cleaned = strip_markdown_json(text)
    if not cleaned:
        raise ValueError('模型返回为空')
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ValueError(f'模型返回非合法 JSON: {exc}') from exc
    if not isinstance(data, dict):
        raise ValueError('模型返回须为 JSON 对象')
    return data
