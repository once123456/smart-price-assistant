from __future__ import annotations

from typing import Any, Protocol

from rerank.query_understanding.models import ParsedQueryUnderstanding


class QueryUnderstandingParser(Protocol):
    def parse(
        self,
        text: str | None,
        *,
        nl_carryover: dict[str, Any] | None = None,
    ) -> ParsedQueryUnderstanding:
        """Parse natural-language query into structured attrs, filters and preferences."""
