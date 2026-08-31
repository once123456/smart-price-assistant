from __future__ import annotations

import re
import unicodedata


def clean_text(text: str | None) -> str:
    """大小写保留的品牌名场景外，统一空白与符号。"""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", str(text))
    text = text.strip()
    text = re.sub(r"[\s\u3000]+", " ", text)
    text = re.sub(r"[【】\[\]()（）]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def clean_text_lower(text: str | None) -> str:
    return clean_text(text).lower()


def to_slug(text: str) -> str:
    lowered = clean_text_lower(text)
    lowered = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "_", lowered)
    return lowered.strip("_") or "unknown"


def normalize_storage_token(spec: str | None) -> str | None:
    if not spec:
        return None
    text = clean_text(spec)
    text = re.sub(r"\s+", "", text, flags=re.I)
    match = re.search(r"(\d+(?:\.\d+)?)\s*(tb|gb)", text, re.I)
    if match:
        value, unit = float(match.group(1)), match.group(2).lower()
        if unit == "tb":
            return f"{int(value * 1024)}gb" if value * 1024 < 1024 else f"{value:g}tb"
        return f"{int(value)}gb"
    return text.lower() if text else None
