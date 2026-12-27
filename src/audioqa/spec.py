"""项目音频资产规格的加载与分类规则。"""
from __future__ import annotations

import json
from copy import deepcopy
from importlib.resources import files
from pathlib import Path
from typing import Any


def default_spec_dict() -> dict[str, Any]:
    raw = files("audioqa").joinpath("data/default_spec.json").read_text(encoding="utf-8")
    return json.loads(raw)


def load_spec(path: str | Path | None = None) -> dict[str, Any]:
    spec = default_spec_dict()
    if path is None:
        return spec
    user = json.loads(Path(path).read_text(encoding="utf-8"))
    return _merge(spec, user)


def _merge(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    merged = deepcopy(base)
    for key, value in overlay.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def category_for(relative_path: str, spec: dict[str, Any]) -> str:
    parts = Path(relative_path).parts
    folders = [part.lower() for part in parts[:-1]]
    by_folder = spec.get("channels", {}).get("by_folder", {})
    for folder in folders:
        if folder in by_folder:
            return folder
    loop_folders = {name.lower() for name in spec.get("loops", {}).get("folders", [])}
    for folder in folders:
        if folder in loop_folders:
            return folder
    return "default"


def expected_channels(relative_path: str, spec: dict[str, Any]) -> int:
    category = category_for(relative_path, spec)
    by_folder = spec.get("channels", {}).get("by_folder", {})
    if category in by_folder:
        return int(by_folder[category])
    return int(spec.get("channels", {}).get("default", 1))


def is_loop_candidate(relative_path: str, spec: dict[str, Any]) -> bool:
    path = Path(relative_path)
    folders = {part.lower() for part in path.parts[:-1]}
    loop_folders = {name.lower() for name in spec.get("loops", {}).get("folders", [])}
    if folders & loop_folders:
        return True
    stem = path.stem.lower()
    tokens = [token.lower() for token in spec.get("loops", {}).get("filename_tokens", [])]
    return any(token in stem for token in tokens)
