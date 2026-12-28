"""Deterministic planner. An LLM may comment, but tools come from this plan."""
from __future__ import annotations

from pathlib import Path
from typing import Any


def infer_intent(text: str) -> str:
    lowered = text.lower()
    mapping = [
        ("combined", "repair_file"),
        ("batch", "repair_batch"),
        ("批量", "repair_batch"),
        ("hum", "repair_hum"),
        ("哼", "repair_hum"),
        ("loud", "normalize_loudness"),
        ("响度", "normalize_loudness"),
        ("sample rate", "resample_audio"),
        ("采样率", "resample_audio"),
        ("silence", "trim_silence"),
        ("静音", "trim_silence"),
        ("clip", "repair_file"),
        ("削波", "repair_file"),
        ("loop", "analyze_loop"),
        ("循环", "analyze_loop"),
        ("profile", "validate_profile"),
        ("配置", "validate_profile"),
        ("monitor", "realtime"),
        ("监听", "realtime"),
        ("scan", "scan_library"),
        ("扫描", "scan_library"),
        ("repair", "repair_file"),
        ("修复", "repair_file"),
    ]
    for needle, intent in mapping:
        if needle in lowered:
            return intent
    return "diagnose"


def _repair_steps(source: str, out_root: Path, tool: str, output_name: str, extra: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    output = str(out_root / output_name)
    params = {"path": source, "output": output, "confirm": False}
    if extra:
        params.update(extra)
    return [
        {"tool": "preview_repair", "params": {"path": source}, "risk": "low"},
        {"tool": tool, "params": params, "risk": "high"},
        {"tool": "validate_repair", "params": {"source": source, "repaired": output}, "risk": "low"},
    ]


def plan_task(text: str, path: str | None = None, output_dir: str | None = None) -> dict[str, Any]:
    intent = infer_intent(text)
    source = str(Path(path).resolve()) if path else ""
    source_path = Path(source) if source else None
    out_root = Path(output_dir).resolve() if output_dir else (Path(source).parent / "agent_out" if source else Path("runs/agent"))
    steps: list[dict[str, Any]] = []
    if source and not (source_path and source_path.is_dir()):
        steps.append({"tool": "inspect_audio", "params": {"path": source}, "risk": "low"})
        steps.append({"tool": "detect_audio_issues", "params": {"path": source}, "risk": "low"})
    if source_path and source_path.is_dir():
        if intent in {"repair_batch", "repair_file", "repair_hum", "normalize_loudness", "trim_silence", "resample_audio"}:
            intent = "repair_batch"
            steps.append(
                {
                    "tool": "repair_batch",
                    "params": {"path": source, "output": str(out_root), "confirm": False},
                    "risk": "high",
                }
            )
        else:
            intent = "scan_library" if intent == "diagnose" else intent
            steps.append({"tool": "scan_library", "params": {"path": source, "output": str(out_root)}, "risk": "low"})
    elif intent == "repair_hum" and source:
        hz = 60.0 if "60" in text else 50.0
        steps.append({"tool": "analyze_spectrum", "params": {"path": source}, "risk": "low"})
        steps.extend(_repair_steps(source, out_root, "repair_hum", "hum_repaired.wav", {"hz": hz}))
    elif intent == "normalize_loudness" and source:
        steps.append({"tool": "measure_loudness", "params": {"path": source}, "risk": "low"})
        steps.extend(_repair_steps(source, out_root, "normalize_loudness", "loudness.wav", {"target_lufs": -16.0}))
    elif intent == "resample_audio" and source:
        steps.extend(_repair_steps(source, out_root, "resample_audio", "resampled.wav", {"target_rate": 48000}))
    elif intent == "trim_silence" and source:
        steps.extend(_repair_steps(source, out_root, "trim_silence", "trimmed.wav"))
    elif intent == "analyze_loop" and source:
        steps.append({"tool": "analyze_loop", "params": {"path": source}, "risk": "low"})
    elif intent == "validate_profile" and source:
        steps.append({"tool": "validate_profile", "params": {"path": source, "profile": "general"}, "risk": "low"})
    elif intent == "scan_library" and source:
        steps.append({"tool": "scan_library", "params": {"path": source, "output": str(out_root)}, "risk": "low"})
    elif intent == "repair_file" and source:
        steps.extend(_repair_steps(source, out_root, "repair_file", "repaired.wav"))
    elif intent == "realtime":
        steps.append({"tool": "list_audio_devices", "params": {}, "risk": "low"})
        steps.append({"tool": "get_live_audio_metrics", "params": {}, "risk": "low"})
        steps.append({"tool": "recommend_dsp_parameters", "params": {}, "risk": "low"})
    if source and not (source_path and source_path.is_dir()):
        steps.append({"tool": "generate_report", "params": {"path": source, "output": str(out_root / "report.json")}, "risk": "low"})
    return {
        "intent": intent,
        "path": source,
        "output_dir": str(out_root),
        "steps": steps,
        "needs_approval": any(step["risk"] == "high" for step in steps),
    }
