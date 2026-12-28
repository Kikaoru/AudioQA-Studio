"""Agent/MCP tool definitions. The language model never edits raw audio."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from audioqa.detect.measure import measure_file
from audioqa.detect.pipeline import analyze_file
from audioqa.dsp import (
    hum_candidates,
    integrated_loudness_lufs,
    normalize_loudness,
    notch_hum,
    peak_rms,
    resample,
    spectrum_magnitude,
)
from audioqa.dsp.backend import backend_status
from audioqa.io import load_audio, write_audio
from audioqa.report import write_json
from audioqa.spec import load_spec

ToolFn = Callable[[dict[str, Any]], dict[str, Any]]


def _schema(properties: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": properties, "required": required or []}


TOOLS: dict[str, dict[str, Any]] = {
    "inspect_audio": {
        "name": "inspect_audio",
        "description": "Measure one audio file and return metrics.",
        "input_schema": _schema({"path": {"type": "string"}}, ["path"]),
        "output_schema": _schema({"metrics": {"type": "object"}, "backend": {"type": "object"}}),
        "constraints": ["path must exist", "does not modify audio"],
        "risk": "low",
        "validation": "file must decode",
    },
    "detect_audio_issues": {
        "name": "detect_audio_issues",
        "description": "Run the existing detector on one file.",
        "input_schema": _schema({"path": {"type": "string"}, "spec": {"type": "string"}}, ["path"]),
        "output_schema": _schema({"findings": {"type": "array"}}),
        "constraints": ["read-only"],
        "risk": "low",
        "validation": "file must decode",
    },
    "analyze_spectrum": {
        "name": "analyze_spectrum",
        "description": "Return frequency and magnitude arrays for one file.",
        "input_schema": _schema({"path": {"type": "string"}, "n_fft": {"type": "integer"}}, ["path"]),
        "output_schema": _schema({"freq": {"type": "array"}, "magnitude": {"type": "array"}}),
        "constraints": ["read-only"],
        "risk": "low",
        "validation": "n_fft must be positive",
    },
    "repair_hum": {
        "name": "repair_hum",
        "description": "Write a copy with a 50/60 Hz notch. Original stays unchanged.",
        "input_schema": _schema(
            {"path": {"type": "string"}, "output": {"type": "string"}, "hz": {"type": "number"}, "confirm": {"type": "boolean"}},
            ["path", "output", "hz", "confirm"],
        ),
        "output_schema": _schema({"output": {"type": "string"}, "revalidated": {"type": "object"}}),
        "constraints": ["confirm must be true", "output must differ from source", "hz is 50 or 60"],
        "risk": "high",
        "validation": "revalidate after write",
    },
    "normalize_loudness": {
        "name": "normalize_loudness",
        "description": "Write a loudness-normalized copy. Original stays unchanged.",
        "input_schema": _schema(
            {
                "path": {"type": "string"},
                "output": {"type": "string"},
                "target_lufs": {"type": "number"},
                "confirm": {"type": "boolean"},
            },
            ["path", "output", "target_lufs", "confirm"],
        ),
        "output_schema": _schema({"output": {"type": "string"}, "revalidated": {"type": "object"}}),
        "constraints": ["confirm must be true", "output must differ from source"],
        "risk": "high",
        "validation": "revalidate after write",
    },
    "resample_audio": {
        "name": "resample_audio",
        "description": "Write a resampled copy. Original stays unchanged.",
        "input_schema": _schema(
            {
                "path": {"type": "string"},
                "output": {"type": "string"},
                "target_rate": {"type": "integer"},
                "confirm": {"type": "boolean"},
            },
            ["path", "output", "target_rate", "confirm"],
        ),
        "output_schema": _schema({"output": {"type": "string"}, "sample_rate": {"type": "integer"}}),
        "constraints": ["confirm must be true", "target_rate between 8000 and 192000"],
        "risk": "high",
        "validation": "revalidate after write",
    },
    "validate_repair": {
        "name": "validate_repair",
        "description": "Re-measure a repaired file and compare with the source.",
        "input_schema": _schema({"source": {"type": "string"}, "repaired": {"type": "string"}}, ["source", "repaired"]),
        "output_schema": _schema({"source_metrics": {"type": "object"}, "repaired_metrics": {"type": "object"}}),
        "constraints": ["read-only"],
        "risk": "low",
        "validation": "both files must decode",
    },
    "generate_report": {
        "name": "generate_report",
        "description": "Analyze one file and write a JSON report.",
        "input_schema": _schema({"path": {"type": "string"}, "output": {"type": "string"}}, ["path", "output"]),
        "output_schema": _schema({"report": {"type": "string"}}),
        "constraints": ["does not modify source audio"],
        "risk": "low",
        "validation": "output path must be writable",
    },
    "list_audio_devices": {
        "name": "list_audio_devices",
        "description": "Enumerate real audio devices. Null devices are omitted.",
        "input_schema": _schema({}),
        "output_schema": _schema({"inputs": {"type": "array"}, "outputs": {"type": "array"}}),
        "constraints": ["read-only"],
        "risk": "low",
        "validation": "backend reports its own error",
    },
    "get_stream_status": {
        "name": "get_stream_status",
        "description": "Return the current monitor stream status.",
        "input_schema": _schema({}),
        "output_schema": _schema({"state": {"type": "string"}}),
        "constraints": ["read-only"],
        "risk": "low",
        "validation": "none",
    },
    "start_audio_monitor": {
        "name": "start_audio_monitor",
        "description": "Start a synthetic or authorized input monitor.",
        "input_schema": _schema({"synthetic": {"type": "boolean"}, "confirm": {"type": "boolean"}}, ["confirm"]),
        "output_schema": _schema({"error": {"type": "string"}}),
        "constraints": ["confirm must be true", "microphone start requires authorization"],
        "risk": "high",
        "validation": "device open error is returned",
    },
    "stop_audio_monitor": {
        "name": "stop_audio_monitor",
        "description": "Stop the monitor stream.",
        "input_schema": _schema({}),
        "output_schema": _schema({"state": {"type": "string"}}),
        "constraints": ["does not delete recordings"],
        "risk": "low",
        "validation": "none",
    },
    "get_live_audio_metrics": {
        "name": "get_live_audio_metrics",
        "description": "Return live meters. Incomplete windows omit final loudness.",
        "input_schema": _schema({}),
        "output_schema": _schema({"meters": {"type": "object"}}),
        "constraints": ["read-only"],
        "risk": "low",
        "validation": "none",
    },
    "inspect_audio_alerts": {
        "name": "inspect_audio_alerts",
        "description": "Return the alert event log.",
        "input_schema": _schema({}),
        "output_schema": _schema({"alerts": {"type": "array"}}),
        "constraints": ["read-only"],
        "risk": "low",
        "validation": "none",
    },
    "recommend_dsp_parameters": {
        "name": "recommend_dsp_parameters",
        "description": "Recommend chain settings from current meters. Does not apply them.",
        "input_schema": _schema({}),
        "output_schema": _schema({"recommendations": {"type": "array"}}),
        "constraints": ["does not change the audio thread"],
        "risk": "low",
        "validation": "none",
    },
    "configure_processing_chain": {
        "name": "configure_processing_chain",
        "description": "Replace the live processing chain.",
        "input_schema": _schema({"chain": {"type": "array"}, "confirm": {"type": "boolean"}}, ["chain", "confirm"]),
        "output_schema": _schema({"count": {"type": "integer"}}),
        "constraints": ["confirm must be true"],
        "risk": "high",
        "validation": "unknown processor types are rejected",
    },
    "update_processor_parameters": {
        "name": "update_processor_parameters",
        "description": "Update one processor in the live chain.",
        "input_schema": _schema({"index": {"type": "integer"}, "params": {"type": "object"}, "confirm": {"type": "boolean"}}, ["index", "params", "confirm"]),
        "output_schema": _schema({"chain": {"type": "array"}}),
        "constraints": ["confirm must be true"],
        "risk": "high",
        "validation": "index must exist",
    },
    "start_recording": {
        "name": "start_recording",
        "description": "Start background recording of the monitor stream.",
        "input_schema": _schema({"path": {"type": "string"}, "confirm": {"type": "boolean"}}, ["path", "confirm"]),
        "output_schema": _schema({"path": {"type": "string"}}),
        "constraints": ["confirm must be true", "does not record without authorization"],
        "risk": "high",
        "validation": "path must be writable",
    },
    "stop_recording": {
        "name": "stop_recording",
        "description": "Stop background recording.",
        "input_schema": _schema({}),
        "output_schema": _schema({"frames": {"type": "integer"}}),
        "constraints": ["audio thread keeps running"],
        "risk": "low",
        "validation": "none",
    },
    "validate_processing_result": {
        "name": "validate_processing_result",
        "description": "Check that live peak and RMS are finite.",
        "input_schema": _schema({}),
        "output_schema": _schema({"ok": {"type": "boolean"}}),
        "constraints": ["read-only"],
        "risk": "low",
        "validation": "meters must be finite",
    },
    "generate_session_report": {
        "name": "generate_session_report",
        "description": "Write a monitor session JSON report.",
        "input_schema": _schema({"path": {"type": "string"}}, ["path"]),
        "output_schema": _schema({"path": {"type": "string"}}),
        "constraints": ["does not modify source audio"],
        "risk": "low",
        "validation": "path must be writable",
    },
}


def list_tools() -> list[dict[str, Any]]:
    return [dict(item) for item in TOOLS.values()]


def get_tool(name: str) -> dict[str, Any]:
    if name not in TOOLS:
        raise KeyError(f"unknown tool: {name}")
    return dict(TOOLS[name])


def _require_confirm(params: dict[str, Any]) -> None:
    if params.get("confirm") is not True:
        raise ValueError("high-risk action requires confirm=true")


def _distinct_output(source: Path, output: Path) -> None:
    if source.resolve() == output.resolve():
        raise ValueError("refusing to overwrite the original file")


def _inspect(params: dict[str, Any]) -> dict[str, Any]:
    path = Path(params["path"])
    metrics, _samples = measure_file(path, path.parent, load_spec(None))
    return {"metrics": metrics.to_dict(), "backend": backend_status()}


def _detect(params: dict[str, Any]) -> dict[str, Any]:
    path = Path(params["path"])
    spec = load_spec(Path(params["spec"]) if params.get("spec") else None)
    result = analyze_file(path, path.parent, spec)
    return {"findings": [item.to_dict() for item in result.findings], "backend": backend_status()}


def _spectrum(params: dict[str, Any]) -> dict[str, Any]:
    path = Path(params["path"])
    samples, rate, _meta = load_audio(path)
    n_fft = int(params.get("n_fft") or 2048)
    if n_fft <= 0:
        raise ValueError("n_fft must be positive")
    freq, mag = spectrum_magnitude(samples, rate, n_fft)
    return {"freq": freq.tolist(), "magnitude": mag.tolist(), "sample_rate": rate}


def _repair_hum(params: dict[str, Any]) -> dict[str, Any]:
    _require_confirm(params)
    source = Path(params["path"])
    output = Path(params["output"])
    _distinct_output(source, output)
    hz = float(params["hz"])
    if hz not in (50.0, 60.0):
        raise ValueError("hz must be 50 or 60")
    samples, rate, _meta = load_audio(source)
    repaired = notch_hum(samples, rate, hz)
    write_audio(output, repaired, rate)
    after, _ = measure_file(output, output.parent, load_spec(None))
    return {"output": str(output), "revalidated": after.to_dict(), "backend": backend_status()}


def _normalize(params: dict[str, Any]) -> dict[str, Any]:
    _require_confirm(params)
    source = Path(params["path"])
    output = Path(params["output"])
    _distinct_output(source, output)
    target = float(params["target_lufs"])
    samples, rate, _meta = load_audio(source)
    repaired = normalize_loudness(samples, rate, target)
    write_audio(output, repaired, rate)
    after, _ = measure_file(output, output.parent, load_spec(None))
    return {
        "output": str(output),
        "before_lufs": integrated_loudness_lufs(samples, rate),
        "after_lufs": after.loudness_lufs,
        "revalidated": after.to_dict(),
    }


def _resample(params: dict[str, Any]) -> dict[str, Any]:
    _require_confirm(params)
    source = Path(params["path"])
    output = Path(params["output"])
    _distinct_output(source, output)
    target = int(params["target_rate"])
    if target < 8000 or target > 192000:
        raise ValueError("target_rate must be between 8000 and 192000")
    samples, rate, _meta = load_audio(source)
    converted = resample(samples, rate, target)
    write_audio(output, converted, target)
    after, _ = measure_file(output, output.parent, load_spec(None))
    return {"output": str(output), "sample_rate": after.sample_rate, "revalidated": after.to_dict()}


def _validate(params: dict[str, Any]) -> dict[str, Any]:
    source = Path(params["source"])
    repaired = Path(params["repaired"])
    before, _ = measure_file(source, source.parent, load_spec(None))
    after, _ = measure_file(repaired, repaired.parent, load_spec(None))
    peak_before, rms_before = peak_rms(load_audio(source)[0])
    peak_after, rms_after = peak_rms(load_audio(repaired)[0])
    hum_before, _ = hum_candidates(load_audio(source)[0], before.sample_rate or 48000)
    hum_after, _ = hum_candidates(load_audio(repaired)[0], after.sample_rate or 48000)
    return {
        "source_metrics": before.to_dict(),
        "repaired_metrics": after.to_dict(),
        "peak_delta": peak_after - peak_before,
        "rms_delta": rms_after - rms_before,
        "hum_before": hum_before,
        "hum_after": hum_after,
    }


def _report(params: dict[str, Any]) -> dict[str, Any]:
    path = Path(params["path"])
    output = Path(params["output"])
    result = analyze_file(path, path.parent, load_spec(None))
    payload = result.to_dict() if hasattr(result, "to_dict") else {"file": str(path)}
    write_json(payload, output)
    return {"report": str(output)}


_SESSION = None


def _session():
    global _SESSION
    if _SESSION is None:
        from audioqa.realtime.engine import MonitorSession

        _SESSION = MonitorSession()
    return _SESSION


def _list_devices(_params: dict[str, Any]) -> dict[str, Any]:
    from audioqa.realtime.engine import list_audio_devices

    return list_audio_devices()


def _stream_status(_params: dict[str, Any]) -> dict[str, Any]:
    return _session().status()


def _start_monitor(params: dict[str, Any]) -> dict[str, Any]:
    _require_confirm(params)
    synthetic = bool(params.get("synthetic", True))
    if not synthetic and params.get("authorized") is not True:
        raise ValueError("microphone or device monitoring requires authorized=true")
    error = _session().start(synthetic=synthetic)
    return {"error": error, "status": _session().status()}


def _stop_monitor(_params: dict[str, Any]) -> dict[str, Any]:
    _session().stop()
    return {"state": "stopped"}


def _live_metrics(_params: dict[str, Any]) -> dict[str, Any]:
    return {"meters": _session().status()["meters"]}


def _alerts(_params: dict[str, Any]) -> dict[str, Any]:
    return {"alerts": _session().status()["alerts"]}


def _recommend(_params: dict[str, Any]) -> dict[str, Any]:
    meters = _session().status()["meters"]
    recs = []
    if meters.get("peak", 0) > 0.9:
        recs.append({"type": "gain", "p0": -3.0, "reason": "peak is close to full scale"})
    if meters.get("dc", 0) > 0.01:
        recs.append({"type": "dc", "reason": "DC offset is elevated"})
    return {"recommendations": recs}


def _configure_chain(params: dict[str, Any]) -> dict[str, Any]:
    _require_confirm(params)
    chain = list(params["chain"])
    allowed = {"gain", "dc", "highpass", "lowpass", "bandpass", "notch", "eq", "gate", "compressor", "limiter", "balance", "width", "mixer", "hum50", "hum60"}
    for item in chain:
        if item.get("type") not in allowed:
            raise ValueError(f"unknown processor: {item.get('type')}")
    _session().set_chain(chain)
    return {"count": len(chain)}


def _update_processor(params: dict[str, Any]) -> dict[str, Any]:
    _require_confirm(params)
    chain = []
    for slot in _session().engine.chain():
        chain.append({"type": slot.type, "enabled": slot.enabled, "p0": slot.p0, "p1": slot.p1, "p2": slot.p2, "p3": slot.p3})
    index = int(params["index"])
    if index < 0 or index >= len(chain):
        raise ValueError("processor index out of range")
    chain[index].update(params["params"])
    _session().set_chain(chain)
    return {"chain": chain}


def _start_recording(params: dict[str, Any]) -> dict[str, Any]:
    _require_confirm(params)
    path = Path(params["path"])
    _session().start_recording(path)
    return {"path": str(path)}


def _stop_recording(_params: dict[str, Any]) -> dict[str, Any]:
    session = _session()
    session.stop_recording()
    return {"frames": session.record_frames, "error": session.record_error}


def _validate_live(_params: dict[str, Any]) -> dict[str, Any]:
    meters = _session().status()["meters"]
    ok = all(np_isfinite(meters.get(key, 0.0)) for key in ("peak", "rms", "dc"))
    return {"ok": ok, "meters": meters}


def np_isfinite(value: Any) -> bool:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return False
    return number == number and abs(number) != float("inf")


def _session_report(params: dict[str, Any]) -> dict[str, Any]:
    path = Path(params["path"])
    _session().save_session(path)
    return {"path": str(path)}


_HANDLERS: dict[str, ToolFn] = {
    "inspect_audio": _inspect,
    "detect_audio_issues": _detect,
    "analyze_spectrum": _spectrum,
    "repair_hum": _repair_hum,
    "normalize_loudness": _normalize,
    "resample_audio": _resample,
    "validate_repair": _validate,
    "generate_report": _report,
    "list_audio_devices": _list_devices,
    "get_stream_status": _stream_status,
    "start_audio_monitor": _start_monitor,
    "stop_audio_monitor": _stop_monitor,
    "get_live_audio_metrics": _live_metrics,
    "inspect_audio_alerts": _alerts,
    "recommend_dsp_parameters": _recommend,
    "configure_processing_chain": _configure_chain,
    "update_processor_parameters": _update_processor,
    "start_recording": _start_recording,
    "stop_recording": _stop_recording,
    "validate_processing_result": _validate_live,
    "generate_session_report": _session_report,
}


def call_tool(name: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    if name not in _HANDLERS:
        raise KeyError(f"unknown tool: {name}")
    payload = dict(params or {})
    schema = TOOLS[name]["input_schema"]
    for key in schema.get("required", []):
        if key not in payload:
            raise ValueError(f"missing parameter: {key}")
    return _HANDLERS[name](payload)
