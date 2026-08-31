"""HTTP Agent 桥接：将能力请求转发到外部服务（热插拔自定义模型）。"""
from __future__ import annotations

import json
import logging
from typing import Any

import requests

logger = logging.getLogger(__name__)


class HttpBridgeError(Exception):
    pass


def post_json(
    url: str,
    payload: dict[str, Any],
    *,
    timeout: int = 60,
    headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """POST JSON 到外部 Agent，响应体须为 JSON 对象。"""
    if not url:
        raise HttpBridgeError('HTTP Agent URL 未配置')

    req_headers = {'Content-Type': 'application/json', **(headers or {})}
    try:
        resp = requests.post(url, json=payload, headers=req_headers, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        logger.warning('HTTP Agent request failed url=%s: %s', url, exc)
        raise HttpBridgeError(str(exc)) from exc
    except json.JSONDecodeError as exc:
        raise HttpBridgeError(f'响应非 JSON: {url}') from exc

    if not isinstance(data, dict):
        raise HttpBridgeError(f'响应须为 JSON 对象: {url}')
    return data
