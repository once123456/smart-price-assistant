from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class ParsedQueryFilters:
    platform_include: list[str] = field(default_factory=list)
    platform_exclude: list[str] = field(default_factory=list)
    seller_include: list[str] = field(default_factory=list)
    seller_exclude: list[str] = field(default_factory=list)
    stock_status: str | None = None
    min_price: float | None = None
    max_price: float | None = None
    is_self_operated: bool | None = None
    is_official_store: bool | None = None
    condition_include: list[str] = field(default_factory=list)
    condition_exclude: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ParsedQueryPreferences:
    prefer_low_price: bool | None = None
    prefer_official_store: bool | None = None
    prefer_self_operated: bool | None = None
    prefer_high_rating: bool | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ParsedQueryUnderstanding:
    raw_text: str
    structured_attrs: dict[str, Any] = field(default_factory=dict)
    filters: ParsedQueryFilters = field(default_factory=ParsedQueryFilters)
    preferences: ParsedQueryPreferences = field(default_factory=ParsedQueryPreferences)
    reasons: list[str] = field(default_factory=list)
    cleared_fields: list[str] = field(default_factory=list)
    confidence: float | None = None
    parser: str = "rule"

    def to_dict(self) -> dict[str, Any]:
        return {
            "raw_text": self.raw_text,
            "structured_attrs": dict(self.structured_attrs),
            "filters": self.filters.to_dict(),
            "preferences": self.preferences.to_dict(),
            "reasons": list(self.reasons),
            "cleared_fields": list(self.cleared_fields),
            "confidence": self.confidence,
            "parser": self.parser,
        }
