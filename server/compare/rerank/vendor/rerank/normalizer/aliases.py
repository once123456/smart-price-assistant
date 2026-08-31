from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from rerank.normalizer.text_utils import clean_text, clean_text_lower, to_slug

DEFAULT_ALIASES = Path(__file__).resolve().parent.parent.parent / "config" / "attr_aliases.json"


class AliasRegistry:
    def __init__(self, path: Path | str | None = None) -> None:
        alias_path = Path(path) if path else DEFAULT_ALIASES
        with alias_path.open(encoding="utf-8") as f:
            data = json.load(f)
        self.brands: dict[str, str] = {
            clean_text_lower(k): v for k, v in data.get("brands", {}).items()
        }
        self.colors: dict[str, str] = {clean_text(k): v for k, v in data.get("colors", {}).items()}
        self.versions: dict[str, str] = {clean_text(k): v for k, v in data.get("versions", {}).items()}
        self.conditions: dict[str, str] = {
            clean_text(k): v for k, v in data.get("conditions", {}).items()
        }

    def canonical_brand(self, value: Any) -> str | None:
        if value in (None, ""):
            return None
        text = clean_text(str(value))
        if not text:
            return None
        key = text.lower()
        if key in self.brands:
            return self.brands[key]
        for alias, canonical in self.brands.items():
            if alias in key or key in alias:
                return canonical
        return text

    def canonical_color(self, value: Any) -> tuple[str | None, str | None]:
        if value in (None, ""):
            return None, None
        text = clean_text(str(value))
        norm = self.colors.get(text) or to_slug(text)
        return text, norm

    def canonical_version(self, value: Any) -> tuple[str | None, str | None]:
        if value in (None, ""):
            return None, None
        text = clean_text(str(value))
        norm = self.versions.get(text) or to_slug(text)
        return text, norm

    def canonical_condition(self, value: Any) -> tuple[str | None, str | None]:
        if value in (None, ""):
            return None, None
        text = clean_text(str(value))
        norm = self.conditions.get(text) or to_slug(text)
        return text, norm
