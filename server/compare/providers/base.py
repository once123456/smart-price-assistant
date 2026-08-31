"""Provider 协议与元数据契约。热插拔见 docs/PROVIDER_PLUGGABLE.md。"""
from typing import Any, Dict, List, Protocol


class VisionRecognizer(Protocol):
    name: str

    def recognize(self, task: Any) -> dict:
        """从 RecognitionTask 生成 attributes dict。"""


class NlParser(Protocol):
    name: str

    def parse_filter(self, query: str) -> dict:
        ...


class AlignmentScorer(Protocol):
    name: str

    def rerank(self, candidates: List[dict], query_item: dict) -> List[dict]:
        ...


def inference_meta(
    vision: str,
    alignment: str,
    nl: str = 'rules',
) -> Dict[str, str]:
    from django.utils import timezone

    return {
        'visionProvider': vision,
        'alignmentProvider': alignment,
        'nlProvider': nl,
        'generatedAt': timezone.now().isoformat(),
    }
