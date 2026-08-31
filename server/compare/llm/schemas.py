"""LLM Agent 输入输出结构（文档化，运行时为 dict）。"""
from compare.llm.nl_query.schemas import SCENE_LIST_REFINE
from compare.llm.platform_selection.schemas import PLATFORM_KEYS
from compare.llm.purchase_decision.schemas import DECISION_TYPES

__all__ = [
    'SCENE_LIST_REFINE',
    'DECISION_TYPES',
    'PLATFORM_KEYS',
]
