from __future__ import annotations

from dataclasses import dataclass

from schemas.schemas import RerankResponse as PydanticRerankResponse

RERANK_VERSION = "v0.2.2"


@dataclass
class ComposedResponse:
    """Pydantic 校验后的正式响应包装。"""

    body: PydanticRerankResponse

    def to_dict(self) -> dict:
        return self.body.model_dump(mode="json", exclude_none=False)


# 兼容旧导出名
RerankResponse = ComposedResponse
RESPONSE_VERSION = RERANK_VERSION
