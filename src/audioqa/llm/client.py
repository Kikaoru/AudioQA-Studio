"""OpenAI-compatible chat client used by LM Studio, DeepSeek, and custom endpoints."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any, Iterator

from audioqa.llm.store import BACKEND_URLS, load_api_key, load_settings


class LLMError(RuntimeError):
    pass


def resolve_base_url(settings: dict[str, Any] | None = None) -> str:
    cfg = settings or load_settings()
    backend = str(cfg.get("backend") or "lmstudio")
    url = str(cfg.get("base_url") or BACKEND_URLS.get(backend) or "")
    return url.rstrip("/")


def _headers(api_key: str) -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


def _request(url: str, payload: dict[str, Any] | None, timeout: float, api_key: str, method: str = "POST") -> dict[str, Any]:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=_headers(api_key), method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise LLMError(f"HTTP {exc.code}: {body[:300]}") from exc
    except urllib.error.URLError as exc:
        raise LLMError(f"connection failed: {exc.reason}") from exc
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise LLMError("backend returned non-JSON") from exc
    if not isinstance(parsed, dict):
        raise LLMError("backend returned a non-object JSON body")
    return parsed


def test_connection(settings: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = settings or load_settings()
    base = resolve_base_url(cfg)
    if not base:
        return {"ok": False, "error": "base URL is empty", "backend": cfg.get("backend")}
    timeout = float(cfg.get("timeout_s") or 30)
    api_key = str(cfg.get("api_key") or load_api_key())
    try:
        payload = _request(f"{base}/models", None, timeout, api_key, method="GET")
        models = payload.get("data") if isinstance(payload.get("data"), list) else []
        names = [str(item.get("id")) for item in models if isinstance(item, dict) and item.get("id")]
        return {"ok": True, "backend": cfg.get("backend"), "base_url": base, "models": names, "error": ""}
    except LLMError as exc:
        return {"ok": False, "backend": cfg.get("backend"), "base_url": base, "models": [], "error": str(exc)}


def chat(
    messages: list[dict[str, str]],
    settings: dict[str, Any] | None = None,
    tools: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    cfg = settings or load_settings()
    base = resolve_base_url(cfg)
    if not base:
        raise LLMError("base URL is empty")
    model = str(cfg.get("model") or "")
    if not model:
        raise LLMError("model is empty")
    timeout = float(cfg.get("timeout_s") or 30)
    retries = max(0, int(cfg.get("retry") or 0))
    api_key = str(cfg.get("api_key") or load_api_key())
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": float(cfg.get("temperature") or 0.2),
        "max_tokens": int(cfg.get("context") or 4096),
        "stream": bool(cfg.get("streaming")),
    }
    if tools:
        payload["tools"] = tools
    last_error = "request failed"
    for attempt in range(retries + 1):
        try:
            if payload["stream"]:
                return _stream_chat(f"{base}/chat/completions", payload, timeout, api_key)
            body = _request(f"{base}/chat/completions", payload, timeout, api_key)
            return _normalize_chat(body)
        except LLMError as exc:
            last_error = str(exc)
            if attempt < retries:
                time.sleep(0.2 * (attempt + 1))
    raise LLMError(last_error)


def _normalize_chat(body: dict[str, Any]) -> dict[str, Any]:
    choices = body.get("choices") or []
    message = {}
    if choices and isinstance(choices[0], dict):
        message = choices[0].get("message") or {}
    usage = body.get("usage") if isinstance(body.get("usage"), dict) else {}
    return {
        "content": str(message.get("content") or ""),
        "tool_calls": message.get("tool_calls") or [],
        "usage": {
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"),
            "total_tokens": usage.get("total_tokens"),
        },
        "raw_model": body.get("model"),
    }


def _stream_chat(url: str, payload: dict[str, Any], timeout: float, api_key: str) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=_headers(api_key), method="POST")
    chunks: list[str] = []
    usage: dict[str, Any] = {}
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            for raw in _iter_sse(response):
                if raw == "[DONE]":
                    break
                try:
                    event = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                choices = event.get("choices") or []
                if choices:
                    delta = choices[0].get("delta") or {}
                    if delta.get("content"):
                        chunks.append(str(delta["content"]))
                if isinstance(event.get("usage"), dict):
                    usage = event["usage"]
    except urllib.error.URLError as exc:
        raise LLMError(f"connection failed: {exc.reason}") from exc
    return {
        "content": "".join(chunks),
        "tool_calls": [],
        "usage": {
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"),
            "total_tokens": usage.get("total_tokens"),
        },
        "raw_model": payload.get("model"),
    }


def _iter_sse(response) -> Iterator[str]:
    for line in response:
        text = line.decode("utf-8").strip()
        if text.startswith("data:"):
            yield text[5:].strip()
