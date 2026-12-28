"""Local LLM settings and API-key storage.

Keys stay in a user-only file. They are never written to source, logs, or reports.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

DEFAULTS: dict[str, Any] = {
    "backend": "lmstudio",
    "mode": "local",
    "base_url": "http://127.0.0.1:1234/v1",
    "model": "",
    "temperature": 0.2,
    "context": 4096,
    "streaming": False,
    "timeout_s": 30.0,
    "retry": 2,
}

BACKEND_URLS = {
    "lmstudio": "http://127.0.0.1:1234/v1",
    "deepseek": "https://api.deepseek.com/v1",
    "openai_compatible": "http://127.0.0.1:1234/v1",
    "custom": "",
}


def home_dir() -> Path:
    override = os.environ.get("AUDIOQA_HOME")
    path = Path(override) if override else Path.home() / ".audioqa"
    path.mkdir(parents=True, exist_ok=True)
    return path


def settings_path() -> Path:
    return home_dir() / "llm.json"


def secrets_path() -> Path:
    return home_dir() / "credentials.json"


def load_settings() -> dict[str, Any]:
    path = settings_path()
    data = dict(DEFAULTS)
    if path.exists():
        loaded = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            data.update({key: loaded[key] for key in DEFAULTS if key in loaded})
    data["api_key_set"] = bool(load_api_key())
    return data


def save_settings(values: dict[str, Any]) -> dict[str, Any]:
    data = load_settings()
    for key in DEFAULTS:
        if key in values:
            data[key] = values[key]
    public = {key: data[key] for key in DEFAULTS}
    settings_path().write_text(json.dumps(public, indent=2), encoding="utf-8")
    if "api_key" in values:
        save_api_key(str(values.get("api_key") or ""))
    return load_settings()


def load_api_key() -> str:
    path = secrets_path()
    if not path.exists():
        return ""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ""
    return str(payload.get("api_key") or "")


def save_api_key(api_key: str) -> None:
    path = secrets_path()
    if not api_key:
        if path.exists():
            path.unlink()
        return
    path.write_text(json.dumps({"api_key": api_key}), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def public_settings() -> dict[str, Any]:
    data = load_settings()
    data.pop("api_key", None)
    data["api_key_set"] = bool(load_api_key())
    return data
