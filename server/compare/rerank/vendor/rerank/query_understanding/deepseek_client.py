from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Callable
from urllib import request


Transport = Callable[[request.Request, float], bytes]


def load_env_file(path: str | Path = ".env") -> dict[str, str]:
    env_path = Path(path)
    if not env_path.exists():
        return {}

    values: dict[str, str] = {}
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def _default_transport(req: request.Request, timeout: float) -> bytes:
    with request.urlopen(req, timeout=timeout) as response:
        return response.read()


def _extract_json_object(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end > start:
            return json.loads(cleaned[start : end + 1])
        raise


class OpenAICompatibleLLMClient:
    """Minimal OpenAI-compatible chat client for JSON extraction."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        timeout_seconds: float = 20.0,
        transport: Transport | None = None,
    ) -> None:
        if not api_key:
            raise ValueError("LLM_API_KEY is required")
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = float(timeout_seconds)
        self.transport = transport or _default_transport

    @classmethod
    def from_env(cls, path: str | Path = ".env") -> "OpenAICompatibleLLMClient":
        file_env = load_env_file(path)

        def get(name: str, default: str = "") -> str:
            return os.environ.get(name) or file_env.get(name) or default

        provider = get("LLM_PROVIDER", "deepseek").lower()
        default_base = "https://api.deepseek.com/v1" if provider == "deepseek" else ""
        return cls(
            api_key=get("LLM_API_KEY"),
            base_url=get("LLM_BASE_URL", default_base),
            model=get("LLM_MODEL", "deepseek-v4-pro"),
            timeout_seconds=float(get("LLM_TIMEOUT_SECONDS", "20")),
        )

    def complete_json(self, prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You extract ecommerce search filters. Return one JSON object only. "
                        "Do not include markdown or explanations."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"{prompt}\n\n"
                        "Return JSON following this schema. Unknown fields are not allowed:\n"
                        f"{json.dumps(schema, ensure_ascii=False)}"
                    ),
                },
            ],
            "temperature": 0,
            "response_format": {"type": "json_object"},
        }
        req = request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        raw = self.transport(req, self.timeout_seconds)
        response = json.loads(raw.decode("utf-8"))
        content = response["choices"][0]["message"]["content"]
        return _extract_json_object(content)


class DeepSeekLLMClient(OpenAICompatibleLLMClient):
    @classmethod
    def from_env(cls, path: str | Path = ".env") -> "DeepSeekLLMClient":
        file_env = load_env_file(path)

        def get(name: str, default: str = "") -> str:
            return os.environ.get(name) or file_env.get(name) or default

        return cls(
            api_key=get("LLM_API_KEY"),
            base_url=get("LLM_BASE_URL", "https://api.deepseek.com/v1"),
            model=get("LLM_MODEL", "deepseek-v4-pro"),
            timeout_seconds=float(get("LLM_TIMEOUT_SECONDS", "20")),
        )
