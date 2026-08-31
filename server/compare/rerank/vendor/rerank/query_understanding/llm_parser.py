from __future__ import annotations

import json
from typing import Any, Protocol

from rerank.query_understanding.filter_parser import QueryFilterParser
from rerank.query_understanding.models import ParsedQueryUnderstanding
from rerank.query_understanding.schema import LLM_QUERY_FILTER_SCHEMA
from rerank.query_understanding.validators import parsed_from_llm_payload


class LLMClientProtocol(Protocol):
    def complete_json(self, prompt: str, schema: dict[str, Any]) -> dict[str, Any] | str:
        """Return a JSON object matching the provided schema."""


class LLMQueryFilterParser:
    """LLM-backed parser with schema validation and rule-based fallback."""

    def __init__(
        self,
        client: LLMClientProtocol | None = None,
        *,
        fallback_parser: QueryFilterParser | None = None,
    ) -> None:
        self.client = client
        self.fallback_parser = fallback_parser or QueryFilterParser()

    def parse(
        self,
        text: str | None,
        *,
        nl_carryover: dict[str, Any] | None = None,
    ) -> ParsedQueryUnderstanding:
        raw_text = (text or "").strip()
        if not raw_text:
            return ParsedQueryUnderstanding(raw_text="")
        if self.client is None:
            return self._fallback(raw_text, "llm_client_missing", nl_carryover=nl_carryover)

        try:
            payload = self.client.complete_json(
                self._build_prompt(raw_text, nl_carryover=nl_carryover),
                LLM_QUERY_FILTER_SCHEMA,
            )
            if isinstance(payload, str):
                payload = json.loads(payload)
            if not isinstance(payload, dict):
                raise ValueError("LLM response is not a JSON object")
            parsed = parsed_from_llm_payload(raw_text, payload)
            if not self._has_signal(parsed):
                return self._fallback(raw_text, "llm_empty_parse", nl_carryover=nl_carryover)
            return parsed
        except Exception as exc:
            return self._fallback(raw_text, f"llm_fallback:{exc.__class__.__name__}", nl_carryover=nl_carryover)

    @staticmethod
    def _build_prompt(raw_text: str, *, nl_carryover: dict[str, Any] | None = None) -> str:
        base = (
            "你是电商比价系统的自然语言过滤解析器。"
            "请只抽取用户明确表达的商品属性、硬过滤条件和软偏好，"
            "不要猜测不存在的条件。平台只能输出 jd、tmall、pdd、douyin。"
            "库存只能输出 in_stock、out_of_stock、preorder、unknown。"
            "价格单位统一为 CNY 数字。"
            "若用户要撤销某类条件，在 cleared_fields 中输出逻辑键，"
            "例如 filters.max_price、filters.platform_include、preferences.prefer_low_price。"
            "只返回 JSON，不要解释。\n\n"
        )
        if nl_carryover:
            prior_filters = nl_carryover.get("filters") or {}
            prior_prefs = nl_carryover.get("preferences") or {}
            combined = nl_carryover.get("combined_raw_text") or nl_carryover.get("last_raw_text") or ""
            base += (
                "上一轮会话上下文（本轮为增量修改，可覆盖或清空）：\n"
                f"combined_raw_text: {combined}\n"
                f"filters: {json.dumps(prior_filters, ensure_ascii=False)}\n"
                f"preferences: {json.dumps(prior_prefs, ensure_ascii=False)}\n\n"
            )
        base += f"用户输入（本轮）：{raw_text}"
        return base

    @staticmethod
    def _has_signal(parsed: ParsedQueryUnderstanding) -> bool:
        filters = parsed.filters.to_dict()
        prefs = parsed.preferences.to_dict()
        return any(
            [
                bool(parsed.structured_attrs),
                bool(parsed.cleared_fields),
                any(v not in (None, [], {}) for v in filters.values()),
                any(v is not None for v in prefs.values()),
            ]
        )

    def _fallback(
        self,
        raw_text: str,
        reason: str,
        *,
        nl_carryover: dict[str, Any] | None = None,
    ) -> ParsedQueryUnderstanding:
        parsed = self.fallback_parser.parse(raw_text, nl_carryover=nl_carryover)
        parsed.parser = "rule_fallback"
        if reason not in parsed.reasons:
            parsed.reasons.append(reason)
        return parsed
