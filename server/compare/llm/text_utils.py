"""LLM 工具输出字段清洗。"""
import json
import re
from typing import Any

_JSON_PUNCT = frozenset('[]",\'{}')


def _is_json_fragment(text: str) -> bool:
    s = text.strip()
    return not s or (len(s) == 1 and s in _JSON_PUNCT) or s in {',', '",', '"],'}


def clean_llm_text_line(text: Any, *, max_len: int = 200) -> str:
    """去掉首尾 JSON/引号残留，折叠空白。"""
    s = str(text or '').strip()
    if not s:
        return ''
    # 剥掉包裹引号或数组括号
    while len(s) >= 2 and (
        (s[0] == '"' and s[-1] == '"')
        or (s[0] == "'" and s[-1] == "'")
        or (s[0] == '[' and s[-1] == ']')
    ):
        s = s[1:-1].strip()
    s = s.strip('[]",\' \t')
    s = re.sub(r'\s+', ' ', s).strip()
    if _is_json_fragment(s):
        return ''
    return s[:max_len]


def coerce_string_list(value: Any, *, max_items: int = 5, max_len: int = 200) -> list[str]:
    """
    将 LLM 的 why/warnings 等字段规范为字符串列表。
    兼容：已是 list、JSON 数组字符串、误传为普通字符串。
    """
    if value is None:
        return []

    items: list[Any]
    if isinstance(value, list):
        items = value
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            return []
        if text.startswith('['):
            try:
                parsed = json.loads(text)
                items = parsed if isinstance(parsed, list) else [text]
            except json.JSONDecodeError:
                items = [text]
        else:
            items = [text]
    else:
        items = [value]

    out: list[str] = []

    def _append_line(line: str) -> bool:
        if line and line not in out:
            out.append(line)
        return len(out) >= max_items

    for item in items:
        if isinstance(item, str) and item.strip().startswith('['):
            nested = coerce_string_list(
                item, max_items=max_items - len(out), max_len=max_len,
            )
            for line in nested:
                if _append_line(line):
                    return out
            continue
        if _append_line(clean_llm_text_line(item, max_len=max_len)):
            break
    return out
