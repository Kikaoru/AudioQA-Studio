"""Local agent memory. The user can view, edit, and delete every record."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from audioqa.llm.store import home_dir


def memory_path() -> Path:
    return home_dir() / "agent_memory.json"


def load_memory() -> dict[str, Any]:
    path = memory_path()
    if not path.exists():
        return {
            "task_context": {},
            "project_config": {},
            "past_scans": [],
            "preferred_parameters": {},
            "approved_profiles": [],
            "completed_repairs": [],
            "knowledge": [],
        }
    return json.loads(path.read_text(encoding="utf-8"))


def save_memory(data: dict[str, Any]) -> dict[str, Any]:
    memory_path().write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


def remember(section: str, value: Any) -> dict[str, Any]:
    data = load_memory()
    if section not in data:
        raise ValueError(f"unknown memory section: {section}")
    current = data[section]
    if isinstance(current, list):
        current.append(value)
    elif isinstance(current, dict) and isinstance(value, dict):
        current.update(value)
    else:
        data[section] = value
    return save_memory(data)


def edit_memory(section: str, value: Any) -> dict[str, Any]:
    data = load_memory()
    if section not in data:
        raise ValueError(f"unknown memory section: {section}")
    data[section] = value
    return save_memory(data)


def delete_memory(section: str | None = None) -> dict[str, Any]:
    if section is None:
        return save_memory(
            {
                "task_context": {},
                "project_config": {},
                "past_scans": [],
                "preferred_parameters": {},
                "approved_profiles": [],
                "completed_repairs": [],
                "knowledge": [],
            }
        )
    data = load_memory()
    if section not in data:
        raise ValueError(f"unknown memory section: {section}")
    data[section] = [] if isinstance(data[section], list) else {}
    return save_memory(data)


def add_knowledge(title: str, body: str, source: str) -> dict[str, Any]:
    if not source:
        raise ValueError("knowledge entries need a source")
    return remember("knowledge", {"title": title, "body": body, "source": source})
