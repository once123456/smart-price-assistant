"""购买决策 Provider。"""
import logging

logger = logging.getLogger(__name__)


class RulePurchasePlanProvider:
    name = 'rule'

    def build_decision(self, task_id: str, product_id: str, device_id: str = '', **_kw) -> dict:
        from compare.commerce.orchestrator import run_purchase_decision_pipeline

        return run_purchase_decision_pipeline(
            task_id, product_id, device_id=device_id, use_llm=False,
        )


class LlmPurchasePlanProvider:
    name = 'llm_v1'

    def build_decision(self, task_id: str, product_id: str, device_id: str = '', **_kw) -> dict:
        from compare.commerce.orchestrator import run_purchase_decision_pipeline

        return run_purchase_decision_pipeline(
            task_id, product_id, device_id=device_id, use_llm=True,
        )


class AgentPurchasePlanProvider:
    """兼容旧名；请使用 HttpPurchasePlanAgent。"""

    name = 'agent_http'

    def __init__(self, url: str):
        from compare.providers.http_agents import HttpPurchasePlanAgent

        self._delegate = HttpPurchasePlanAgent(url)

    def build_decision(self, task_id: str, product_id: str, device_id: str = '', **_kw) -> dict:
        return self._delegate.build_decision(task_id, product_id, device_id=device_id, **_kw)
