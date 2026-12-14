import logging
import time
from typing import Any, Dict, List, Optional

import requests

logger = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://api.proxyapi.ru/v1"
# gpt-4o-mini is a reliable default (gpt-5-mini may spend tokens on reasoning and return empty content with small limits).
DEFAULT_MODEL = "openai/gpt-4o-mini"


class ProxyAPIClient:
    """Minimal OpenAI-compatible client for ProxyAPI (https://api.proxyapi.ru)."""

    def __init__(
        self,
        api_key: str,
        model: str = DEFAULT_MODEL,
        base_url: str = DEFAULT_BASE_URL,
        timeout: int = 60,
    ):
        if not api_key:
            raise ValueError("PROXYAPI_KEY is not set")
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def chat_completions(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 500,
    ) -> str:
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        last_exc: Optional[Exception] = None
        for attempt in range(2):
            try:
                resp = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
                if resp.status_code >= 400:
                    # Log status and a short body for diagnostics (no secrets).
                    body = (resp.text or "")[:500]
                    logger.error("ProxyAPI HTTP %s: %s", resp.status_code, body)
                resp.raise_for_status()
                data = resp.json()
                choices = data.get("choices") or []
                if not choices:
                    raise RuntimeError("ProxyAPI response did not contain choices")
                message = choices[0].get("message") or {}
                content = message.get("content")
                if content is None:
                    raise RuntimeError("ProxyAPI response did not contain message content")
                if not str(content).strip():
                    # Some models (e.g. reasoning models) may return empty content when token budget is exhausted.
                    raise RuntimeError("ProxyAPI returned empty content (try another model or increase max_tokens)")
                return content
            except requests.RequestException as e:
                last_exc = e
                if attempt == 0:
                    time.sleep(1)
                    continue
                raise
        raise RuntimeError(f"ProxyAPI request failed: {last_exc}")
