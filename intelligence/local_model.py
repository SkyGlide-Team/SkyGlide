"""Small shared model adapter for a locally hosted compatible chat server.

No implicit model download, cloud fallback, browser, or API key collection.
For an approved GPU host, forward its inference port securely to loopback.
"""
import ipaddress
import json
from urllib.parse import urlsplit
from urllib.request import (HTTPRedirectHandler, ProxyHandler, Request, build_opener)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class LocalChatModel:
    def __init__(self, base_url: str, model: str, *, timeout_seconds: float = 60,
                 json_mode: bool = True, max_tokens: int = 512):
        url = urlsplit(base_url)
        try:
            loopback = url.hostname == "localhost" or ipaddress.ip_address(url.hostname).is_loopback
        except (ValueError, TypeError):
            loopback = False
        if (url.scheme not in {"http", "https"} or not loopback or url.username or url.password
            or url.query or url.fragment or not model.strip()):
            raise ValueError("explicit model ID and loopback-only inference URL required")
        if timeout_seconds <= 0 or max_tokens <= 0:
            raise ValueError("positive inference budgets required")
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._model = model
        self._timeout = timeout_seconds
        self._json_mode = json_mode
        self._max_tokens = max_tokens
        # Do not send model messages through configured HTTP proxies or redirects.
        self._opener = build_opener(ProxyHandler({}), _NoRedirect())

    def __call__(self, system_prompt: str, user_json: str, response_schema: dict) -> str:
        payload = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system_prompt + "\nJSON schema:\n" +
                 json.dumps(response_schema, ensure_ascii=False)},
                {"role": "user", "content": user_json},
            ],
            "temperature": 0,
            "max_tokens": self._max_tokens,
            "stream": False,
        }
        if self._json_mode:
            payload["response_format"] = {"type": "json_object"}
        req = Request(self._url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                      headers={"Content-Type":"application/json"}, method="POST")
        with self._opener.open(req, timeout=self._timeout) as response:
            raw = response.read(1_000_001)
        if len(raw) > 1_000_000:
            raise ValueError("model response exceeds transport budget")
        result = json.loads(raw)
        value = result["choices"][0]["message"]["content"]
        if not isinstance(value, str):
            raise ValueError("model must return an actual JSON string")
        return value
