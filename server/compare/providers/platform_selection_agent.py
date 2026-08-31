"""平台选择 Provider。"""
import logging

logger = logging.getLogger(__name__)


class RulePlatformSelectionProvider:
    name = 'rule'

    def enrich_summary(
        self,
        task_id: str,
        items: list,
        recall_stats: list,
        device_id: str = '',
        *,
        offers=None,
        summary=None,
    ) -> dict:
        from compare.commerce.orchestrator import run_platform_selection_pipeline

        ai_decision, _, summary_obj = run_platform_selection_pipeline(
            task_id,
            items,
            recall_stats,
            device_id=device_id,
            use_llm=False,
            offers=offers,
            summary=summary,
        )
        return {
            'aiDecision': ai_decision,
            'bestOfferSummary': summary_obj.to_dict(),
        }


class LlmPlatformSelectionProvider:
    name = 'llm_v1'

    def enrich_summary(
        self,
        task_id: str,
        items: list,
        recall_stats: list,
        device_id: str = '',
        *,
        offers=None,
        summary=None,
    ) -> dict:
        from compare.commerce.orchestrator import run_platform_selection_pipeline

        ai_decision, _, summary_obj = run_platform_selection_pipeline(
            task_id,
            items,
            recall_stats,
            device_id=device_id,
            use_llm=True,
            offers=offers,
            summary=summary,
        )
        return {
            'aiDecision': ai_decision,
            'bestOfferSummary': summary_obj.to_dict(),
        }
