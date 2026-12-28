"""Diagnosis reads measurements first. Model text is stored separately."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from audioqa.agent.registry import call_tool
from audioqa.llm.client import LLMError, chat
from audioqa.llm.store import load_settings


def diagnose_file(path: str | Path, ask_model: bool = False) -> dict[str, Any]:
    source = str(Path(path))
    measured = call_tool("inspect_audio", {"path": source})
    findings = call_tool("detect_audio_issues", {"path": source})
    report = {
        "measured": measured["metrics"],
        "findings": findings["findings"],
        "inference": None,
        "proposed_actions": [],
        "verified": None,
        "model": {"available": False, "error": ""},
    }
    issues = [item for item in findings["findings"] if item.get("severity") in {"warning", "error"}]
    for item in issues:
        repair = item.get("repair")
        if repair:
            report["proposed_actions"].append({"repair": repair, "code": item.get("code"), "source": "detector"})
    if ask_model:
        settings = load_settings()
        try:
            reply = chat(
                [
                    {
                        "role": "system",
                        "content": "Explain the measured audio findings. Do not invent numbers. Use only the provided measurements.",
                    },
                    {"role": "user", "content": str({"metrics": report["measured"], "findings": report["findings"]})},
                ],
                settings,
            )
            report["inference"] = reply["content"]
            report["model"] = {"available": True, "usage": reply.get("usage"), "error": ""}
        except LLMError as exc:
            report["model"] = {"available": False, "error": str(exc)}
            report["inference"] = None
    return report
