from __future__ import annotations

import random
from typing import Any

TEXT_FIELD_ORDER = ["category", "brand", "title", "description", "cond"]
NUM_TEXT_FIELDS = len(TEXT_FIELD_ORDER)
FIELD_TAGS = ["[CAT]", "[BRAND]", "[TITLE]", "[ATTR]", "[COND]"]


def _truncate(text: str, max_chars: int) -> str:
    text = (text or "").strip()
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 3] + "..."


def format_product_text(
    *,
    category: str = "",
    brand: str = "",
    title: str = "",
    description: str = "",
    is_secondhand: bool | None = None,
    max_desc_chars: int = 200,
) -> str:
    """Canonical text template shared by Item / Query towers."""
    desc = _truncate(description, max_desc_chars)
    cond = "unknown" if is_secondhand is None else ("1" if is_secondhand else "0")
    parts = [
        f"[CAT] {(category or '').strip()}",
        f"[BRAND] {(brand or '').strip()}",
        f"[TITLE] {(title or '').strip()}",
        f"[ATTR] {desc}",
        f"[COND] secondhand={cond}",
    ]
    return "\n".join(parts)


def _cond_line(is_secondhand: bool | None) -> str:
    cond = "unknown" if is_secondhand is None else ("1" if is_secondhand else "0")
    return f"[COND] secondhand={cond}"


def format_field_texts(
    *,
    category: str = "",
    brand: str = "",
    title: str = "",
    description: str = "",
    is_secondhand: bool | None = None,
    max_desc_chars: int = 200,
) -> list[str]:
    """One OpenCLIP string per field (field_fusion mode)."""
    desc = _truncate(description, max_desc_chars)
    return [
        f"[CAT] {(category or '').strip()}",
        f"[BRAND] {(brand or '').strip()}",
        f"[TITLE] {(title or '').strip()}",
        f"[ATTR] {desc}",
        _cond_line(is_secondhand),
    ]


def apply_field_dropout(
    field_texts: list[str],
    dropout_prob: float,
    rng: random.Random | None = None,
) -> tuple[list[str], list[bool]]:
    """Blank individual fields; mask False means dropped (excluded from fusion)."""
    rng = rng or random.Random()
    kept: list[str] = []
    mask: list[bool] = []
    for i, line in enumerate(field_texts):
        if rng.random() < dropout_prob:
            kept.append(f"{FIELD_TAGS[i]} ")
            mask.append(False)
        else:
            kept.append(line)
            mask.append(True)
    return kept, mask


def apply_text_dropout(
    text: str,
    dropout_prob: float,
    rng: random.Random | None = None,
) -> str:
    """Randomly blank fields to simulate VLM missing / wrong fields."""
    rng = rng or random.Random()
    lines = text.split("\n")
    kept: list[str] = []
    for line in lines:
        if rng.random() < dropout_prob:
            tag = line.split("]", 1)[0] + "]"
            kept.append(f"{tag} ")
        else:
            kept.append(line)
    return "\n".join(kept)


def maybe_wrong_category(
    category: str,
    candidates: list[str] | None,
    noise_prob: float,
    rng: random.Random | None = None,
) -> str:
    rng = rng or random.Random()
    if not candidates or rng.random() >= noise_prob:
        return category
    wrong = [c for c in candidates if c != category]
    if not wrong:
        return category
    return rng.choice(wrong)


def sample_to_text_fields(sample: dict[str, Any], max_desc_chars: int = 200) -> dict[str, Any]:
    return {
        "category": sample.get("ground_truth_category") or "",
        "brand": sample.get("ground_truth_brand") or "",
        "title": sample.get("product_title") or "",
        "description": sample.get("product_description") or "",
        "is_secondhand": sample.get("ground_truth_is_secondhand"),
        "max_desc_chars": max_desc_chars,
        "candidates": sample.get("potential_product_categories") or [],
    }
