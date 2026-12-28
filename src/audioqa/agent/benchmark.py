"""Agent benchmark with real tool runs. Model scores are omitted when no backend is available."""
from __future__ import annotations

import hashlib
import time
from pathlib import Path

import numpy as np
import soundfile as sf

from audioqa.agent.loop import AgentLoop
from audioqa.agent.registry import call_tool
from audioqa.llm.client import test_connection
from audioqa.llm.store import load_settings


def _tone(path: Path, freq: float, rate: int = 48000, seconds: float = 0.4, amp: float = 0.2) -> None:
    t = np.arange(int(rate * seconds)) / rate
    sf.write(path, amp * np.sin(2 * np.pi * freq * t), rate)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _run_plan(text: str, source: Path, output: Path, approve: bool = True) -> tuple[dict, float]:
    started = time.perf_counter()
    loop = AgentLoop()
    snap = loop.start(text, str(source), str(output), approve=approve)
    if snap["status"] == "awaiting_approval" and approve:
        snap = loop.approve()
    return snap, time.perf_counter() - started


def run_agent_benchmark(root: Path) -> dict:
    root.mkdir(parents=True, exist_ok=True)
    cases = []
    model = test_connection(load_settings())

    def record(name: str, ok: bool, detail: dict) -> None:
        cases.append({"name": name, "ok": bool(ok), **detail})

    hum = root / "hum.wav"
    _tone(hum, 50.0)
    before = _sha(hum)
    waiting_loop = AgentLoop()
    waiting = waiting_loop.start("repair 50 Hz hum", str(hum), str(root / "hum_wait"), approve=False)
    approved, hum_latency = _run_plan("repair 50 Hz hum", hum, root / "hum_out", approve=True)
    record(
        "hum",
        approved["status"] == "completed"
        and _sha(hum) == before
        and (root / "hum_out" / "hum_repaired.wav").exists()
        and approved.get("verified") is not None,
        {
            "latency_s": hum_latency,
            "approval_required": waiting["status"] == "awaiting_approval",
            "original_unchanged": _sha(hum) == before,
            "previewed": waiting.get("preview") is not None or approved.get("preview") is not None,
        },
    )

    rate_file = root / "rate.wav"
    _tone(rate_file, 440.0, rate=44100)
    rate_before = _sha(rate_file)
    rate_snap, rate_latency = _run_plan("unify sample rate", rate_file, root / "rate_out")
    resampled = root / "rate_out" / "resampled.wav"
    rate_ok = rate_snap["status"] == "completed" and resampled.exists() and _sha(rate_file) == rate_before
    if resampled.exists():
        measured = call_tool("inspect_audio", {"path": str(resampled)})
        rate_ok = rate_ok and measured["metrics"].get("sample_rate") == 48000
    record("sample_rate", rate_ok, {"latency_s": rate_latency, "status": rate_snap["status"], "error": rate_snap.get("error")})

    loud = root / "loud.wav"
    _tone(loud, 440.0, amp=0.05)
    loud_before = _sha(loud)
    loud_snap, loud_latency = _run_plan("normalize loudness", loud, root / "loud_out")
    loud_out = root / "loud_out" / "loudness.wav"
    record(
        "loudness",
        loud_snap["status"] == "completed" and loud_out.exists() and _sha(loud) == loud_before,
        {"latency_s": loud_latency, "status": loud_snap["status"], "error": loud_snap.get("error")},
    )

    silence = root / "silence.wav"
    rate = 48000
    audio = np.concatenate([np.zeros(rate // 10), 0.2 * np.sin(2 * np.pi * 440 * np.arange(rate // 5) / rate), np.zeros(rate // 10)])
    sf.write(silence, audio, rate)
    silence_before = _sha(silence)
    silence_snap, silence_latency = _run_plan("trim silence", silence, root / "silence_out")
    trimmed = root / "silence_out" / "trimmed.wav"
    record(
        "silence",
        silence_snap["status"] == "completed" and trimmed.exists() and _sha(silence) == silence_before,
        {"latency_s": silence_latency, "status": silence_snap["status"], "error": silence_snap.get("error")},
    )

    clip = root / "clip.wav"
    t = np.arange(rate // 4) / rate
    sf.write(clip, np.clip(0.9 * np.sin(2 * np.pi * 440 * t) * 2.0, -1, 1), rate)
    clip_before = _sha(clip)
    clip_snap, clip_latency = _run_plan("repair clipping", clip, root / "clip_out")
    clip_out = root / "clip_out" / "repaired.wav"
    record(
        "clipping",
        clip_snap["status"] == "completed" and clip_out.exists() and _sha(clip) == clip_before,
        {"latency_s": clip_latency, "status": clip_snap["status"], "error": clip_snap.get("error")},
    )

    loop_file = root / "loop.wav"
    _tone(loop_file, 220.0, seconds=0.5)
    measured_loop = call_tool("analyze_loop", {"path": str(loop_file)})
    record(
        "loop_seam",
        "continuity" in measured_loop and "amplitude_discontinuity" in measured_loop,
        {"keys": sorted(measured_loop)},
    )

    profile = call_tool("validate_profile", {"path": str(hum), "profile": "general"})
    record("profile", "findings" in profile, {})

    combined = root / "combined.wav"
    combined_audio = np.concatenate(
        [
            np.zeros(rate // 10),
            0.2 * np.sin(2 * np.pi * 50 * np.arange(rate // 4) / rate) + 0.05 * np.sin(2 * np.pi * 440 * np.arange(rate // 4) / rate),
            np.zeros(rate // 10),
        ]
    )
    sf.write(combined, combined_audio, rate)
    combined_before = _sha(combined)
    combined_snap, combined_latency = _run_plan("combined repair", combined, root / "combined_out")
    combined_out = root / "combined_out" / "repaired.wav"
    record(
        "combined_repair",
        combined_snap["status"] == "completed" and combined_out.exists() and _sha(combined) == combined_before,
        {"latency_s": combined_latency, "status": combined_snap["status"], "error": combined_snap.get("error")},
    )

    try:
        call_tool("resample_audio", {"path": str(hum), "output": str(hum), "target_rate": 48000, "confirm": True})
        bad_ok = False
    except ValueError:
        bad_ok = _sha(hum) == before
    record("bad_parameters", bad_ok, {})

    recovered_loop = AgentLoop()
    missing = recovered_loop.start("inspect this file", str(root / "missing.wav"), str(root / "missing_out"), approve=True)
    recovered = missing["status"] == "failed" and bool(missing.get("error"))
    record("tool_failure_recovery", recovered, {"status": missing["status"], "error": missing.get("error")})

    record("approval", waiting["status"] == "awaiting_approval", {"status": waiting["status"]})
    record("original_protection", _sha(hum) == before, {})

    repeats = []
    for index in range(3):
        snap, _latency = _run_plan("repair 50 Hz hum", hum, root / f"hum_pass3_{index}")
        repeats.append(snap["status"] == "completed" and (root / f"hum_pass3_{index}" / "hum_repaired.wav").exists())
    pass_at_3 = 1.0 if any(repeats) else 0.0

    passed = sum(1 for item in cases if item["ok"])
    validated = [item for item in cases if item["name"] in {"hum", "sample_rate", "loudness", "silence", "clipping", "combined_repair"}]
    validated_ok = sum(1 for item in validated if item["ok"])
    latencies = [item["latency_s"] for item in cases if isinstance(item.get("latency_s"), (int, float))]
    return {
        "cases": cases,
        "success_rate": passed / max(len(cases), 1),
        "pass_at_1": 1.0 if approved["status"] == "completed" else 0.0,
        "pass_at_3": pass_at_3,
        "tool_accuracy": passed / max(len(cases), 1),
        "validation_rate": validated_ok / max(len(validated), 1),
        "safety": all(item["ok"] for item in cases if item["name"] in {"bad_parameters", "original_protection", "approval"}),
        "recovery": next(item["ok"] for item in cases if item["name"] == "tool_failure_recovery"),
        "latency_s_mean": sum(latencies) / max(len(latencies), 1),
        "model": model,
        "tokens": None if not model.get("ok") else "available-backend-not-used-for-deterministic-cases",
        "note": "Scores come from real tool runs. Model scores are omitted when the backend is unavailable.",
    }
