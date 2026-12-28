"""Game-audio monitoring on an authorized input, loopback, or external stream.

A system mix cannot separate internal game tracks. Unity, Unreal, FMOD, and
Wwise runtime connections are not implemented; connector interfaces are reserved.
"""
from __future__ import annotations

import time

from audioqa.realtime.engine import MonitorSession, list_audio_devices


def start_game_monitor(session: MonitorSession, source: str = "synthetic") -> dict:
    if source not in {"synthetic", "input", "loopback", "external"}:
        raise ValueError("source must be synthetic, input, loopback, or external")
    devices = list_audio_devices()
    if source == "loopback" and not devices.get("loopback_supported"):
        return {
            "source": source,
            "error": "loopback is not supported by the active host API",
            "note": "A system mix cannot separate internal game tracks.",
            "engine_connectors": _connectors(),
        }
    error = session.start(synthetic=(source == "synthetic"), loopback=(source == "loopback"))
    return {
        "source": source,
        "error": error,
        "note": "A system mix cannot separate internal game tracks.",
        "engine_connectors": _connectors(),
        "hardware_present": devices["hardware_present"],
    }


def live_game_report(session: MonitorSession, profile: dict | None = None) -> dict:
    status = session.status()
    meters = status["meters"]
    anomalies = [event for event in status["alerts"] if not event.get("recovered")]
    comparison = {}
    if profile:
        peak_limit = float(profile.get("peak_limit", 0.99))
        comparison = {
            "peak": meters.get("peak"),
            "peak_limit": peak_limit,
            "peak_ok": meters.get("peak", 0) <= peak_limit,
        }
    return {
        "generated_at": time.time(),
        "status": status["state"],
        "meters": meters,
        "anomalies": anomalies,
        "profile_comparison": comparison,
        "note": "A system mix cannot separate internal game tracks.",
        "engine_connectors": _connectors(),
    }


def connector_interface(engine: str) -> dict:
    if engine not in {"unity", "unreal", "fmod", "wwise"}:
        raise ValueError("unknown engine connector")
    return {"engine": engine, "connected": False, "reason": "runtime connector is reserved"}


def _connectors() -> dict:
    return {
        "unity": "reserved",
        "unreal": "reserved",
        "fmod": "reserved",
        "wwise": "reserved",
    }
