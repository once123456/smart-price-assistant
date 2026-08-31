"""自然语言解析 Provider。默认 rules；USE_REAL_LLM + API Key 时走 DeepSeek Agent。"""
import logging

from compare.llm.nl_query import rules as nl_rules

logger = logging.getLogger(__name__)


class RuleNlParser:
    name = 'rules'

    def parse_filter(self, query: str, task_id=None, **_kw) -> dict:
        return nl_rules.parse_nl_filter(
            query,
            existing_tags=_kw.get('existing_tags'),
            existing_supplement=_kw.get('existing_supplement'),
        )


class LlmNlParser:
    name = 'llm_v1'

    def parse_filter(self, query: str, task_id=None, **_kw) -> dict:
        try:
            from compare.llm.nl_query.agent import run_nl_query_agent
            from compare.llm.schemas import SCENE_LIST_REFINE

            return run_nl_query_agent(
                query,
                SCENE_LIST_REFINE,
                task_id=task_id,
                existing_tags=_kw.get('existing_tags'),
                existing_supplement=_kw.get('existing_supplement'),
            )
        except Exception as exc:
            logger.warning('LlmNlParser.parse_filter fallback: %s', exc)
            return RuleNlParser().parse_filter(
                query,
                task_id,
                existing_tags=_kw.get('existing_tags'),
                existing_supplement=_kw.get('existing_supplement'),
            )
