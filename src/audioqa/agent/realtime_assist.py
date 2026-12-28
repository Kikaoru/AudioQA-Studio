"""Realtime assistant. Runs on the control thread, never in the audio callback."""
from __future__ import annotations

from typing import Any

from audioqa.agent.registry import call_tool
from audioqa.llm.client import LLMError, chat
from audioqa.llm.store import load_settings


def assist_realtime(ask_model: bool = False) -> dict[str, Any]:
    devices = call_tool("list_audio_devices", {})
    status = call_tool("get_stream_status", {})
    metrics = call_tool("get_live_audio_metrics", {})
    alerts = call_tool("inspect_audio_alerts", {})
    recommendation = call_tool("recommend_dsp_parameters", {})
    payload = {
        "measured": {
            "devices": devices,
            "status": {key: status[key] for key in ("state", "sample_rate", "buffer_frames", "callback_ms", "underruns", "overruns") if key in status},
            "meters": metrics.get("meters"),
            "alerts": alerts.get("alerts"),
        },
        "proposed_actions": recommendation.get("recommendations"),
        "inference": None,
        "model": {"available": False, "error": ""},
        "note": "Assistant work stays off the audio thread. Model failure does not stop the stream.",
    }
    if ask_model:
        try:
            reply = chat(
                [
                    {"role": "system", "content": "Explain the live meters. Do not invent values. Do not ask to start microphone recording."},
                    {"role": "user", "content": str(payload["measured"])},
                ],
                load_settings(),
            )
            payload["inference"] = reply["content"]
            payload["model"] = {"available": True, "usage": reply.get("usage"), "error": ""}
        except LLMError as exc:
            payload["model"] = {"available": False, "error": str(exc)}
    return payload
