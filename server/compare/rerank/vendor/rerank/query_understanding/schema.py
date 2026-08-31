from __future__ import annotations

LLM_QUERY_FILTER_SCHEMA: dict = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "structured_attrs": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "brand": {"type": ["string", "null"]},
                "model": {"type": ["string", "null"]},
                "storage": {"type": ["string", "null"]},
                "color": {"type": ["string", "null"]},
                "category": {"type": ["string", "null"]},
                "condition": {"type": ["string", "null"]},
                "spec": {"type": ["string", "null"]},
            },
        },
        "filters": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "platform_include": {"type": "array", "items": {"type": "string"}},
                "platform_exclude": {"type": "array", "items": {"type": "string"}},
                "seller_include": {"type": "array", "items": {"type": "string"}},
                "seller_exclude": {"type": "array", "items": {"type": "string"}},
                "stock_status": {
                    "type": ["string", "null"],
                    "enum": ["in_stock", "out_of_stock", "preorder", "unknown", None],
                },
                "min_price": {"type": ["number", "null"], "minimum": 0},
                "max_price": {"type": ["number", "null"], "minimum": 0},
                "is_self_operated": {"type": ["boolean", "null"]},
                "is_official_store": {"type": ["boolean", "null"]},
                "condition_include": {"type": "array", "items": {"type": "string"}},
                "condition_exclude": {"type": "array", "items": {"type": "string"}},
            },
        },
        "preferences": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "prefer_low_price": {"type": ["boolean", "null"]},
                "prefer_official_store": {"type": ["boolean", "null"]},
                "prefer_self_operated": {"type": ["boolean", "null"]},
                "prefer_high_rating": {"type": ["boolean", "null"]},
            },
        },
        "confidence": {"type": ["number", "null"], "minimum": 0, "maximum": 1},
        "reasons": {"type": "array", "items": {"type": "string"}},
        "cleared_fields": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["structured_attrs", "filters", "preferences"],
}
