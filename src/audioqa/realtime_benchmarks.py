"""Measured real-time callback timings. Hardware numbers are omitted when no device exists."""
from __future__ import annotations

import os
import platform
import time
from pathlib import Path

from audioqa.realtime.engine import MonitorSession, list_audio_devices, probe_audio_device


def _rss_kib() -> int:
    status = Path("/proc/self/status")
    if not status.exists():
        return 0
    for line in status.read_text(encoding="utf-8").splitlines():
        if line.startswith("VmRSS:"):
            return int(line.split()[1])
    return 0


def run_realtime_benchmarks(seconds: float = 1.0) -> str:
    devices = list_audio_devices()
    lines = [
        "# Real-time engine measurements",
        "",
        "These numbers were measured on the machine that generated this section. They are not estimates.",
        "",
        f"- Machine: {platform.platform()} | Python {platform.python_version()} | CPU count {os.cpu_count()}",
        f"- Backend: {devices['backend']} | host API: {devices.get('host_api') or 'unknown'}",
        f"- Hardware present: {devices['hardware_present']}",
        f"- Loopback supported: {devices['loopback_supported']}",
        "",
        "Buffer duration is `buffer_frames / sample_rate`. It is not end-to-end latency.",
        "Software latency here is the engine buffer duration plus measured callback time.",
        "Measured end-to-end latency requires a loopback cable or hardware round trip and is not reported on this machine.",
        "",
    ]
    if not devices["hardware_present"]:
        lines.append("No real audio device was enumerated. Hardware callback, underrun, and end-to-end numbers are omitted.")
        probe = probe_audio_device()
        lines.append(f"Hardware probe: {probe['error'] or 'failed'}")
        lines.append("")
    lines.extend(
        [
            "## Synthetic stream, 48000 Hz",
            "",
            "| Buffer | Buffer duration ms | Callback P50 ms | Callback P95 ms | Callback P99 ms | Callback max ms | DSP ms | Software latency ms | CPU RSS KiB | Underruns | Overruns | Dropped frames | Callbacks |",
            "| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for frames in (64, 128, 256, 512):
        session = MonitorSession()
        before = _rss_kib()
        error = session.start(synthetic=True, sample_rate=48000, channels=1, buffer_frames=frames)
        if error:
            lines.append(f"| {frames} | start failed: {error} |")
            continue
        time.sleep(max(0.3, seconds))
        status = session.status()
        after = _rss_kib()
        session.stop()
        software = status["buffer_duration_ms"] + status["callback_ms"]
        lines.append(
            "| {buf} | {dur:.3f} | {p50:.4f} | {p95:.4f} | {p99:.4f} | {mx:.4f} | {dsp:.4f} | {sw:.3f} | {rss} | {under} | {over} | {drop} | {cb} |".format(
                buf=frames,
                dur=status["buffer_duration_ms"],
                p50=status["callback_p50_ms"],
                p95=status["callback_p95_ms"],
                p99=status["callback_p99_ms"],
                mx=status["callback_max_ms"],
                dsp=status["dsp_ms"],
                sw=software,
                rss=after or before,
                under=status["underruns"],
                over=status["overruns"],
                drop=status["dropped_frames"],
                cb=status["callbacks"],
            )
        )
    lines.extend(
        [
            "",
            "## Limits",
            "",
            "- Synthetic timings measure the processing callback, not a hardware round trip.",
            "- Hardware buffer sweeps run only when a real device opens at that size.",
            "- Loudness meters are uncertified approximations.",
            "",
        ]
    )
    return "\n".join(lines)
