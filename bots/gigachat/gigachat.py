import os, uuid, time, logging, requests

logger = logging.getLogger(__name__)

OAUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
API_BASE_URL_DEFAULT = "https://api.giga.chat/v1"


class GigaChatClient:
    """Minimal GigaChat API client based on the official docs in GigaChatAPI/.

    - Gets access token via POST /api/v2/oauth (token is valid for ~30 minutes).
    - Calls chat completions via POST {api_base}/chat/completions.
    """

    def __init__(
        self,
        auth_key: str,
        scope: str = "GIGACHAT_API_PERS",
        model: str = "GigaChat-2",
        api_base_url: str = API_BASE_URL_DEFAULT,
        verify_ssl: bool = True,
        timeout: int = 30,
    ):
        if not auth_key:
            raise ValueError("GIGACHAT_AUTH_KEY is not set")
        self.auth_key = auth_key
        self.scope = scope
        self.model = model
        self.api_base_url = api_base_url.rstrip("/")
        self.verify_ssl = verify_ssl
        self.timeout = timeout
        self._access_token = None
        self._expires_at_ms = 0

    def _token_is_valid(self) -> bool:
        # Refresh a bit earlier than actual expiry to avoid edge cases.
        return bool(self._access_token) and (time.time() * 1000) < (self._expires_at_ms - 60_000)

    def get_access_token(self) -> str:
        if self._token_is_valid():
            return self._access_token

        auth_value = self.auth_key.strip()
        if not (auth_value.lower().startswith("basic ") or auth_value.lower().startswith("bearer ")):
            auth_value = f"Basic {auth_value}"
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "RqUID": str(uuid.uuid4()),
            "Authorization": auth_value,
        }
        data = {"scope": self.scope}

        resp = requests.post(
            OAUTH_URL,
            headers=headers,
            data=data,
            verify=self.verify_ssl,
            timeout=self.timeout,
        )
        resp.raise_for_status()
        payload = resp.json()
        token = payload.get("access_token")
        expires_at = payload.get("expires_at", 0)
        if not token:
            raise RuntimeError("GigaChat OAuth response did not contain access_token")
        self._access_token = token
        self._expires_at_ms = int(expires_at)
        logger.info("GigaChat access token refreshed")
        return token

    def chat_completions(self, messages, temperature: float = 0.7, max_tokens: int = 1024) -> str:
        token = self.get_access_token()
        # Эндпоинт: https://api.giga.chat/chat/completions (без /v1 в пути)
        url = f"{self.api_base_url}/chat/completions"
        headers = {
            "Accept": "application/json",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        resp = requests.post(url, headers=headers, json=body, verify=self.verify_ssl, timeout=self.timeout)
        resp.raise_for_status()
        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError("GigaChat response did not contain choices")
        message = choices[0].get("message") or {}
        content = message.get("content")
        if content is None:
            raise RuntimeError("GigaChat response did not contain message content")
        return content
