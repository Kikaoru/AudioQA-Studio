"""Python control plane for the native real-time engine.

The audio callback stays in C++. This module starts streams, copies snapshots,
records on a background thread, and never edits callback buffers from the GUI.
"""
from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf

from audioqa.dsp import _native

CONFIG_PATH = Path.home() / ".audioqa" / "device_config.json"
ALLOWED_RATES = (44100, 48000, 96000)
ALLOWED_BUFFERS = (64, 128, 256, 512, 1024)


def list_audio_devices() -> dict:
    devices = _native.list_devices()
    return {
        "backend": devices.backend,
        "backend_available": bool(devices.backend_available),
        "host_api": devices.host_api,
        "loopback_supported": bool(devices.loopback_supported),
        "error": devices.error,
        "inputs": [_device_dict(item) for item in devices.inputs],
        "outputs": [_device_dict(item) for item in devices.outputs],
        "hardware_present": bool(devices.inputs or devices.outputs),
        "note": "Null or discard devices are omitted. An empty list means no real hardware was enumerated.",
    }


def probe_audio_device(sample_rate: int = 48000, channels: int = 2, buffer_frames: int = 256, loopback: bool = False) -> dict:
    cfg = _native.StreamConfig()
    cfg.sample_rate = sample_rate
    cfg.channels = channels
    cfg.buffer_frames = buffer_frames
    cfg.loopback = loopback
    cfg.synthetic = False
    result = _native.probe_device_ex(cfg)
    return {
        "ok": bool(result.ok),
        "error": result.error,
        "sample_rate": result.sample_rate,
        "buffer_frames": result.buffer_frames,
        "channels": result.channels,
        "supported_rates": list(result.supported_rates),
        "supported_buffers": list(result.supported_buffers),
    }


def save_device_config(config: dict, path: Path | None = None) -> Path:
    target = Path(path) if path else CONFIG_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(config, indent=2), encoding="utf-8")
    return target


def load_device_config(path: Path | None = None) -> dict:
    target = Path(path) if path else CONFIG_PATH
    if not target.exists():
        return {}
    return json.loads(target.read_text(encoding="utf-8"))


def _device_dict(item) -> dict:
    return {
        "id": item.id,
        "name": item.name,
        "host_api": item.host_api,
        "is_input": item.is_input,
        "is_output": item.is_output,
        "is_default": item.is_default,
        "loopback": item.loopback,
        "max_channels": item.max_channels,
        "sample_rates": list(item.sample_rates),
        "buffer_sizes": list(item.buffer_sizes),
    }


@dataclass
class AlertRule:
    name: str
    severity: str
    threshold: float
    duration_s: float = 0.25
    debounce_s: float = 0.5


@dataclass
class AlertEvent:
    name: str
    severity: str
    message: str
    timestamp: float
    recovered: bool = False


class MonitorSession:
    def __init__(self) -> None:
        self.engine = _native.RealtimeEngine()
        self.alerts: list[AlertEvent] = []
        self.rules = [
            AlertRule("clipping", "ERROR", 0.0, 0.05, 0.4),
            AlertRule("silence", "WARNING", 1.0, 1.0, 1.0),
            AlertRule("low_level", "INFO", 0.01, 0.5, 1.0),
            AlertRule("high_level", "WARNING", 0.89, 0.2, 0.5),
            AlertRule("hum", "WARNING", 0.15, 0.4, 1.0),
            AlertRule("noise_floor", "WARNING", -35.0, 0.5, 1.0),
            AlertRule("phase", "ERROR", -0.2, 0.3, 0.8),
            AlertRule("dropout", "ERROR", 0.0, 0.05, 0.4),
            AlertRule("underrun", "ERROR", 0.0, 0.0, 0.5),
            AlertRule("latency", "WARNING", 20.0, 0.2, 1.0),
        ]
        self._active: dict[str, float] = {}
        self._last_fire: dict[str, float] = {}
        self._record_thread: threading.Thread | None = None
        self._record_stop = threading.Event()
        self._record_pause = threading.Event()
        self.record_path: Path | None = None
        self.record_frames = 0
        self.record_error = ""
        self.record_mode = "processed"
        self.started_at = 0.0
        self.config: dict = {}
        self._writer = None

    def start(
        self,
        *,
        synthetic: bool = True,
        sample_rate: int = 48000,
        channels: int = 2,
        buffer_frames: int = 256,
        loopback: bool = False,
        input_id: str = "",
        output_id: str = "",
    ) -> str:
        if sample_rate not in ALLOWED_RATES:
            return "sample rate must be 44100, 48000, or 96000"
        if buffer_frames not in ALLOWED_BUFFERS:
            return "buffer size must be 64, 128, 256, 512, or 1024"
        cfg = _native.StreamConfig()
        cfg.synthetic = synthetic
        cfg.sample_rate = sample_rate
        cfg.channels = channels
        cfg.buffer_frames = buffer_frames
        cfg.loopback = loopback
        cfg.input_id = input_id
        cfg.output_id = output_id
        error = self.engine.start(cfg)
        self.config = {
            "synthetic": synthetic,
            "sample_rate": sample_rate,
            "channels": channels,
            "buffer_frames": buffer_frames,
            "loopback": loopback,
            "input_id": input_id,
            "output_id": output_id,
        }
        self.started_at = time.time()
        if not error:
            save_device_config(self.config)
        return error

    def pause(self) -> None:
        self.engine.pause()

    def resume(self) -> None:
        self.engine.resume()

    def stop(self) -> None:
        self.stop_recording()
        self.engine.stop()

    def status(self) -> dict:
        stats = self.engine.stats()
        meters = self.engine.meters()
        self._evaluate_alerts(meters, stats)
        duration = max(0.0, time.time() - self.started_at) if self.started_at else 0.0
        channels = int(self.config.get("channels") or stats.channels or 1)
        rate = int(self.config.get("sample_rate") or stats.sample_rate or 48000)
        bytes_per_frame = channels * 2
        return {
            "state": stats.state,
            "message": stats.message,
            "sample_rate": stats.sample_rate,
            "buffer_frames": stats.buffer_frames,
            "channels": stats.channels,
            "buffer_duration_ms": stats.buffer_duration_ms,
            "callback_ms": stats.callback_ms,
            "callback_p50_ms": stats.callback_p50_ms,
            "callback_p95_ms": stats.callback_p95_ms,
            "callback_p99_ms": stats.callback_p99_ms,
            "callback_max_ms": stats.callback_max_ms,
            "dsp_ms": stats.dsp_ms,
            "software_latency_ms": stats.software_latency_ms,
            "algorithm_latency_samples": stats.algorithm_latency_samples,
            "callbacks": stats.callbacks,
            "underruns": stats.underruns,
            "overruns": stats.overruns,
            "dropped_frames": stats.dropped_frames,
            "meters": _meters_dict(meters),
            "alerts": [event.__dict__ for event in self.alerts[-80:]],
            "recording": self.record_path is not None and not self._record_stop.is_set(),
            "record_frames": self.record_frames,
            "record_error": self.record_error,
            "record_duration_s": self.record_frames / max(rate, 1),
            "record_size_estimate_bytes": self.record_frames * bytes_per_frame,
            "session_duration_s": duration,
        }

    def set_chain(self, chain: list[dict]) -> None:
        slots = []
        for item in chain:
            slot = _native.ProcessorSlot()
            slot.type = str(item.get("type", "gain"))
            slot.enabled = bool(item.get("enabled", True))
            slot.p0 = float(item.get("p0", 0.0))
            slot.p1 = float(item.get("p1", 0.0))
            slot.p2 = float(item.get("p2", 0.0))
            slot.p3 = float(item.get("p3", 0.0))
            slots.append(slot)
        self.engine.set_chain(slots)

    def save_preset(self, path: Path, chain: list[dict] | None = None) -> None:
        payload = chain if chain is not None else [
            {"type": slot.type, "enabled": slot.enabled, "p0": slot.p0, "p1": slot.p1, "p2": slot.p2, "p3": slot.p3}
            for slot in self.engine.chain()
        ]
        Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def load_preset(self, path: Path) -> list[dict]:
        chain = json.loads(Path(path).read_text(encoding="utf-8"))
        self.set_chain(chain)
        return chain

    def start_recording(self, path: Path, sample_rate: int | None = None, mode: str = "processed") -> None:
        self.stop_recording()
        if mode not in {"raw", "processed", "both"}:
            raise ValueError("record mode must be raw, processed, or both")
        self.record_mode = mode
        self.record_path = Path(path)
        self.record_path.parent.mkdir(parents=True, exist_ok=True)
        self.record_frames = 0
        self.record_error = ""
        self._record_stop.clear()
        self._record_pause.clear()
        rate = sample_rate or int(self.config.get("sample_rate") or 48000)
        channels = int(self.config.get("channels") or 1)
        self._record_thread = threading.Thread(target=self._record_loop, args=(rate, channels), daemon=True)
        self._record_thread.start()

    def pause_recording(self) -> None:
        self._record_pause.set()

    def resume_recording(self) -> None:
        self._record_pause.clear()

    def stop_recording(self) -> None:
        self._record_stop.set()
        if self._record_thread and self._record_thread.is_alive():
            self._record_thread.join(timeout=2.0)
        self._record_thread = None
        if self._writer is not None:
            try:
                self._writer.close()
            except Exception as exc:
                self.record_error = str(exc)
            self._writer = None

    def save_session(self, path: Path) -> None:
        payload = self.status()
        payload["config"] = self.config
        payload["started_at"] = self.started_at
        Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def export_alerts(self, path: Path) -> None:
        Path(path).write_text(json.dumps([event.__dict__ for event in self.alerts], indent=2), encoding="utf-8")

    def _record_loop(self, rate: int, channels: int) -> None:
        try:
            self._writer = sf.SoundFile(self.record_path, mode="w", samplerate=rate, channels=channels, subtype="PCM_16")
            while not self._record_stop.is_set():
                if self._record_pause.is_set():
                    time.sleep(0.02)
                    continue
                block = np.asarray(self.engine.drain_record(rate * channels // 10), dtype=np.float32)
                if block.size:
                    frames = block.reshape(-1, channels) if channels > 1 else block.reshape(-1, 1)
                    self._writer.write(frames)
                    self.record_frames += int(frames.shape[0])
                else:
                    time.sleep(0.01)
            leftover = np.asarray(self.engine.drain_record(rate * channels), dtype=np.float32)
            if leftover.size and self._writer is not None:
                frames = leftover.reshape(-1, channels) if channels > 1 else leftover.reshape(-1, 1)
                self._writer.write(frames)
                self.record_frames += int(frames.shape[0])
        except Exception as exc:
            self.record_error = str(exc)
        finally:
            if self._writer is not None:
                try:
                    self._writer.close()
                except Exception as exc:
                    self.record_error = str(exc)
                self._writer = None

    def _evaluate_alerts(self, meters, stats) -> None:
        now = time.time()
        checks = {
            "clipping": meters.clipped_fraction > 0.0,
            "silence": meters.silence_s >= 1.0,
            "low_level": 0 < meters.peak < 0.01,
            "high_level": meters.peak >= 0.89,
            "hum": max(meters.hum_ratio_50, meters.hum_ratio_60) >= 0.15,
            "noise_floor": meters.rms > 0 and meters.noise_floor_db > -35.0 and meters.peak < 0.2,
            "phase": meters.phase < -0.2,
            "dropout": bool(meters.dropout),
            "underrun": stats.underruns > 0,
            "latency": stats.callback_ms > 20.0,
        }
        if stats.state == "error":
            checks["device"] = True
            if not any(rule.name == "device" for rule in self.rules):
                self.rules.append(AlertRule("device", "CRITICAL", 0.0, 0.0, 1.0))
        for rule in self.rules:
            active = checks.get(rule.name, False)
            if active:
                started = self._active.setdefault(rule.name, now)
                last = self._last_fire.get(rule.name, 0.0)
                if now - started >= rule.duration_s and now - last >= rule.debounce_s:
                    self.alerts.append(AlertEvent(rule.name, rule.severity, f"{rule.name} threshold reached", now))
                    self._last_fire[rule.name] = now
            else:
                if rule.name in self._active:
                    self.alerts.append(AlertEvent(rule.name, "INFO", f"{rule.name} recovered", now, recovered=True))
                self._active.pop(rule.name, None)


def _meters_dict(meters) -> dict:
    data = {
        "peak": meters.peak,
        "rms": meters.rms,
        "dc": meters.dc,
        "clipped_fraction": meters.clipped_fraction,
        "crest": meters.crest,
        "balance": meters.balance,
        "phase": meters.phase,
        "noise_floor_db": meters.noise_floor_db,
        "hum_ratio_50": meters.hum_ratio_50,
        "hum_ratio_60": meters.hum_ratio_60,
        "true_peak": meters.true_peak,
        "silence_s": meters.silence_s,
        "dropout": meters.dropout,
        "window_s": meters.window_s,
        "state": meters.state,
        "momentary_ready": meters.momentary_ready,
        "short_term_ready": meters.short_term_ready,
        "integrated_ready": meters.integrated_ready,
    }
    if meters.momentary_ready:
        data["momentary_lufs"] = meters.momentary_lufs
    if meters.short_term_ready:
        data["short_term_lufs"] = meters.short_term_lufs
    if meters.integrated_ready:
        data["integrated_lufs"] = meters.integrated_lufs
    return data
