from __future__ import annotations

from copy import deepcopy
from typing import Any

from rerank.query_understanding.models import ParsedQueryUnderstanding

FILTER_OVERRIDE_KEYS = (
    "platform_include",
    "platform_exclude",
    "seller_include",
    "seller_exclude",
    "stock_status",
    "min_price",
    "max_price",
    "is_self_operated",
    "is_official_store",
    "condition_include",
    "condition_exclude",
)

PREFERENCE_OVERRIDE_KEYS = (
    "prefer_low_price",
    "prefer_official_store",
    "prefer_self_operated",
    "prefer_high_rating",
)

LIST_FILTER_KEYS = frozenset(
    {
        "platform_include",
        "platform_exclude",
        "seller_include",
        "seller_exclude",
        "condition_include",
        "condition_exclude",
    }
)

_REASON_LIST_KEY_PREFIXES: dict[str, tuple[str, ...]] = {
    "platform_include": ("platform_include:",),
    "platform_exclude": ("platform_exclude:", "platform_resolved:"),
    "seller_include": ("seller_include:",),
    "seller_exclude": ("seller_exclude:",),
    "condition_include": ("condition_include:",),
    "condition_exclude": ("condition_exclude:",),
}


def active_filter_list_keys(parsed: ParsedQueryUnderstanding) -> set[str]:
    """List filter keys touched by this parse turn (safe to override with empty lists)."""

    active: set[str] = set()
    for reason in parsed.reasons:
        for key, prefixes in _REASON_LIST_KEY_PREFIXES.items():
            if any(reason.startswith(prefix) for prefix in prefixes):
                active.add(key)
    for path in parsed.cleared_fields:
        if path.startswith("filters."):
            active.add(path.split(".", 1)[1])
    return active


def _is_empty(value: Any) -> bool:
    return value in (None, "", [], {})


def merge_missing(target: dict[str, Any], source: dict[str, Any]) -> None:
    """Fill only empty target fields (first-turn / carryover fill-gap semantics)."""
    for key, value in source.items():
        if _is_empty(value):
            continue
        if _is_empty(target.get(key)):
            target[key] = value


def merge_override(
    target: dict[str, Any],
    source: dict[str, Any],
    keys: tuple[str, ...],
    *,
    empty_list_keys: frozenset[str] | None = None,
) -> None:
    """Replace target fields when source provides a non-empty value."""
    for key in keys:
        if key not in source:
            continue
        value = source[key]
        if (
            empty_list_keys
            and key in empty_list_keys
            and key in LIST_FILTER_KEYS
            and isinstance(value, list)
        ):
            target[key] = deepcopy(value)
            continue
        if _is_empty(value):
            continue
        target[key] = deepcopy(value)


def normalize_carryover(carryover: Any) -> dict[str, Any] | None:
    if carryover is None:
        return None
    if isinstance(carryover, dict):
        return carryover
    model_dump = getattr(carryover, "model_dump", None)
    if callable(model_dump):
        return model_dump(mode="json")
    return None


def snapshot_explicit_fields(query: dict[str, Any]) -> dict[str, Any]:
    """Capture non-empty filters/preferences/structured_attrs from the incoming request."""

    snapshot: dict[str, Any] = {}
    for section in ("structured_attrs", "filters", "preferences"):
        payload = query.get(section)
        if not isinstance(payload, dict):
            continue
        kept: dict[str, Any] = {}
        for key, value in payload.items():
            if not _is_empty(value):
                kept[key] = deepcopy(value)
        if kept:
            snapshot[section] = kept
    return snapshot


def restore_explicit_fields(query: dict[str, Any], snapshot: dict[str, Any]) -> None:
    """Re-apply explicit request fields after carryover and NL merge."""

    for section, fields in snapshot.items():
        if not isinstance(fields, dict):
            continue
        bucket = query.setdefault(section, {})
        if not isinstance(bucket, dict):
            continue
        for key, value in fields.items():
            bucket[key] = deepcopy(value)


def apply_clears(query: dict[str, Any], cleared_fields: list[str]) -> None:
    """Clear logical filter/preference keys by dotted path."""

    for path in cleared_fields:
        parts = path.split(".", 1)
        if len(parts) != 2:
            continue
        section, key = parts
        bucket = query.get(section)
        if not isinstance(bucket, dict):
            continue
        if key in LIST_FILTER_KEYS:
            bucket[key] = []
        else:
            bucket[key] = None


def normalize_platform_filters(filters: dict[str, Any]) -> None:
    """Remove platforms from include when also excluded (exclude wins)."""

    include = filters.get("platform_include")
    exclude = filters.get("platform_exclude")
    if not isinstance(include, list) or not isinstance(exclude, list):
        return
    exclude_set = {str(x) for x in exclude}
    filters["platform_include"] = [str(x) for x in include if str(x) not in exclude_set]


def finalize_query_nl(query: dict[str, Any]) -> None:
    filters = query.get("filters")
    if isinstance(filters, dict):
        normalize_platform_filters(filters)


def apply_carryover_to_query(query: dict[str, Any], carryover: dict[str, Any]) -> int:
    """Seed query filters/preferences/structured_attrs from previous turn."""

    prior_turn = int(carryover.get("nl_turn") or 0)
    for field in ("structured_attrs", "filters", "preferences"):
        payload = carryover.get(field)
        if not isinstance(payload, dict):
            continue
        bucket = query.setdefault(field, {})
        if isinstance(bucket, dict):
            merge_missing(bucket, payload)
    return prior_turn


def apply_parsed_turn(
    query: dict[str, Any],
    parsed: ParsedQueryUnderstanding,
    *,
    override: bool = True,
) -> None:
    """Merge current NL parse: clears first, then override or fill missing."""

    structured = query.setdefault("structured_attrs", {})
    filters = query.setdefault("filters", {})
    preferences = query.setdefault("preferences", {})

    if not isinstance(structured, dict) or not isinstance(filters, dict) or not isinstance(preferences, dict):
        return

    if parsed.cleared_fields:
        apply_clears(query, parsed.cleared_fields)

    parsed_filters = parsed.filters.to_dict()
    parsed_prefs = parsed.preferences.to_dict()

    if override:
        merge_override(structured, parsed.structured_attrs, tuple(parsed.structured_attrs.keys()))
        merge_override(
            filters,
            parsed_filters,
            FILTER_OVERRIDE_KEYS,
            empty_list_keys=frozenset(active_filter_list_keys(parsed)),
        )
        merge_override(preferences, parsed_prefs, PREFERENCE_OVERRIDE_KEYS)
    else:
        merge_missing(structured, parsed.structured_attrs)
        merge_missing(filters, parsed_filters)
        merge_missing(preferences, parsed_prefs)

    finalize_query_nl(query)


def build_parsed_meta(
    query: dict[str, Any],
    *,
    parsed: ParsedQueryUnderstanding | None,
    prior_nl_turn: int,
    had_carryover: bool,
) -> dict[str, Any]:
    """Debug / response metadata for multi-turn NL."""

    current_raw = (query.get("raw_text") or query.get("ocr_text") or "").strip()
    combined_parts: list[str] = []
    prev_raw = carryover_raw_text(query.get("nl_carryover"))
    if prev_raw:
        combined_parts.append(prev_raw)
    if current_raw:
        combined_parts.append(current_raw)

    nl_turn = prior_nl_turn
    if current_raw:
        nl_turn += 1
    elif had_carryover and prior_nl_turn > 0:
        nl_turn = prior_nl_turn

    meta: dict[str, Any] = {
        "nl_turn": nl_turn,
        "combined_raw_text": " | ".join(combined_parts) if combined_parts else None,
        "had_carryover": had_carryover,
        "cleared_fields": [],
    }
    if parsed is not None:
        meta.update(parsed.to_dict())
        meta["cleared_fields"] = list(parsed.cleared_fields)
    else:
        meta.setdefault("raw_text", current_raw or None)
        meta.setdefault("parser", None)
        meta.setdefault("reasons", [])
        meta.setdefault("cleared_fields", [])
    return meta


def carryover_raw_text(carryover: Any) -> str:
    if not isinstance(carryover, dict):
        return ""
    return str(carryover.get("combined_raw_text") or carryover.get("last_raw_text") or "").strip()
