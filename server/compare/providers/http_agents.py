"""基于 HTTP 的 Provider 实现（对接自建 Agent / 任意推理服务）。"""
from __future__ import annotations

import logging

from compare.providers.http_bridge import HttpBridgeError, post_json

logger = logging.getLogger(__name__)


class HttpNlParser:
    """NL 筛选：POST {query, taskId?, existing_tags?, ...} → filters 结构。"""

    name = 'http_nl'

    def __init__(self, url: str, timeout: int = 60):
        self.url = url
        self.timeout = timeout

    def parse_filter(self, query: str, task_id=None, **_kw) -> dict:
        try:
            return post_json(
                self.url,
                {
                    'query': query,
                    'taskId': task_id,
                    'existing_tags': _kw.get('existing_tags'),
                    'existing_supplement': _kw.get('existing_supplement'),
                },
                timeout=self.timeout,
            )
        except HttpBridgeError as exc:
            logger.warning('HttpNlParser fallback to rules: %s', exc)
            from compare.providers.nl_parser import RuleNlParser

            return RuleNlParser().parse_filter(query, task_id, **_kw)


class HttpVisionRecognizer:
    """视觉识物：POST {taskId, imageUrl?} → attributes dict。"""

    name = 'http_vision'

    def __init__(self, url: str, timeout: int = 120):
        self.url = url
        self.timeout = timeout

    def recognize(self, task) -> dict:
        image_url = ''
        if getattr(task, 'image', None):
            try:
                image_url = task.image.url
            except Exception:
                image_url = ''
        payload = {
            'taskId': str(getattr(task, 'task_id', '')),
            'imageUrl': image_url,
        }
        return post_json(self.url, payload, timeout=self.timeout)


class HttpPurchasePlanAgent:
    """购买方案：POST {taskId, productId, deviceId?} → purchase decision。"""

    name = 'http_purchase_plan'

    def __init__(self, url: str, timeout: int = 60):
        self.url = url
        self.timeout = timeout

    def build_decision(
        self,
        task_id: str,
        product_id: str,
        device_id: str = '',
        **_kw,
    ) -> dict:
        try:
            return post_json(
                self.url,
                {
                    'taskId': task_id,
                    'productId': product_id,
                    'deviceId': device_id,
                },
                timeout=self.timeout,
            )
        except HttpBridgeError as exc:
            logger.warning('HttpPurchasePlanAgent fallback to rule: %s', exc)
            from compare.providers.purchase_plan_agent import RulePurchasePlanProvider

            return RulePurchasePlanProvider().build_decision(
                task_id, product_id, device_id=device_id, **_kw,
            )
