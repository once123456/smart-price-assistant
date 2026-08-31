from __future__ import annotations

from typing import Any

from rerank.rerank_service import RerankService, rerank_dict


class RerankPipeline:
    """兼容旧入口的薄包装；实际编排由 RerankService 负责。"""

    def __init__(self, service: RerankService | None = None) -> None:
        self.service = service or RerankService()

    def run(self, request: dict[str, Any]) -> dict[str, Any]:
        return self.service.rerank_dict(request)


def rerank(request: dict[str, Any]) -> dict[str, Any]:
    return rerank_dict(request)
