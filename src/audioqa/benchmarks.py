"""Measured DSP benchmarks. Numbers in the returned markdown come from this run."""
from __future__ import annotations

import os
import platform
import statistics
import time
from pathlib import Path

import numpy as np
import soundfile as sf

from audioqa.dsp import python_backend

try:
    from audioqa.dsp import native_backend
except Exception:  # pragma: no cover
    native_backend = None


def _machine() -> str:
    return (
        f"{platform.system()} {platform.release()} {platform.machine()} | "
        f"Python {platform.python_version()} | CPU count {os.cpu_count()} | "
        f"processor {platform.processor() or 'unknown'}"
    )


def _time_call(fn, repeat: int = 5, warmup: int = 1) -> dict:
    for _ in range(warmup):
        fn()
    samples = []
    for _ in range(repeat):
        start = time.perf_counter()
        fn()
        samples.append(time.perf_counter() - start)
    samples.sort()
    return {
        "total_s": sum(samples),
        "avg_s": statistics.mean(samples),
        "p50_s": samples[len(samples) // 2],
        "p95_s": samples[min(len(samples) - 1, int(round(0.95 * (len(samples) - 1))))],
        "repeat": repeat,
    }


def _rss_kb() -> int | None:
    status = Path("/proc/self/status")
    if not status.exists():
        return None
    for line in status.read_text(encoding="utf-8").splitlines():
        if line.startswith("VmRSS:"):
            return int(line.split()[1])
    return None


def run_benchmarks(file_count: int = 100) -> str:
    rate = 48000
    frames = rate  # 1 second
    t = np.arange(frames) / rate
    tone = (0.3 * np.sin(2 * np.pi * 440 * t)).astype(np.float64)
    stereo = np.stack([tone, tone], axis=1)
    native_ok = bool(native_backend is not None and native_backend.NATIVE_AVAILABLE)

    rows = []

    def add(name: str, py_fn, nt_fn=None):
        py = _time_call(py_fn)
        nt = _time_call(nt_fn) if native_ok and nt_fn is not None else None
        speedup = (py["avg_s"] / nt["avg_s"]) if nt and nt["avg_s"] > 0 else None
        rows.append((name, py, nt, speedup))

    add("peak_rms", lambda: python_backend.peak_rms(stereo), lambda: native_backend.peak_rms(stereo))
    add(
        "fft_rfft_magnitude",
        lambda: np.abs(np.fft.rfft(tone)),
        lambda: native_backend._require().rfft_magnitude(tone) if native_ok else None,
    )

    def _python_stft():
        hop = 256
        n_fft = 1024
        window = np.hanning(n_fft)
        frames = []
        for start in range(0, len(tone) - n_fft + 1, hop):
            frames.append(np.abs(np.fft.rfft(tone[start:start + n_fft] * window)))
        return frames

    add(
        "stft_magnitude",
        _python_stft,
        lambda: native_backend._require().stft_magnitude(tone, 1024, 256, "hann") if native_ok else None,
    )
    add(
        "hum_candidates",
        lambda: python_backend.hum_candidates(tone, rate),
        lambda: native_backend.hum_candidates(tone, rate),
    )
    add(
        "notch_hum",
        lambda: python_backend.notch_hum(tone, rate, 50.0),
        lambda: native_backend.notch_hum(tone, rate, 50.0),
    )
    add(
        "resample_48k_to_44k",
        lambda: python_backend.resample(stereo, 48000, 44100),
        lambda: native_backend.resample(stereo, 48000, 44100),
    )

    # Disk vs DSP: write a small batch, then measure decode separately from peak/RMS.
    requested = max(1, int(file_count))
    scales = [n for n in (10, 100, 1000, 10000) if n <= requested]
    if requested not in scales:
        scales.append(requested)
    batch_notes = []
    work = Path("runs") / "bench_wavs"
    work.mkdir(parents=True, exist_ok=True)
    rss_before = _rss_kb()
    for count in scales:
        try:
            paths = []
            disk_start = time.perf_counter()
            for index in range(count):
                path = work / f"tone_{index:05d}.wav"
                if not path.exists():
                    sf.write(path, tone[:2400], rate)
                paths.append(path)
            disk_write_s = time.perf_counter() - disk_start
            decode_start = time.perf_counter()
            decoded = [sf.read(path, dtype="float64")[0] for path in paths]
            decode_s = time.perf_counter() - decode_start
            dsp_py_start = time.perf_counter()
            for audio in decoded:
                python_backend.peak_rms(audio)
            dsp_py_s = time.perf_counter() - dsp_py_start
            dsp_nt_s = None
            if native_ok:
                dsp_nt_start = time.perf_counter()
                for audio in decoded:
                    native_backend.peak_rms(audio)
                dsp_nt_s = time.perf_counter() - dsp_nt_start
            batch_notes.append(
                {
                    "count": count,
                    "disk_write_s": disk_write_s,
                    "decode_s": decode_s,
                    "dsp_python_s": dsp_py_s,
                    "dsp_native_s": dsp_nt_s,
                }
            )
        except Exception as exc:
            batch_notes.append({"count": count, "error": str(exc)})
            break
    rss_after = _rss_kb()

    lines = [
        "# AudioQA Studio benchmarks",
        "",
        "These numbers were measured on the machine that generated this file. They are not estimates.",
        "",
        f"- Machine: {_machine()}",
        f"- Native backend available: {native_ok}",
        f"- Warmup: 1 untimed call; repeats: 5",
        f"- Signal: 1.0 s stereo 440 Hz tone at 48 kHz unless noted",
        f"- Process RSS before/after batch: {rss_before} / {rss_after} KiB",
        "",
        "## Kernel timings",
        "",
        "| Kernel | Python total s | Python avg s | Python P50 s | Python P95 s | Native total s | Native avg s | Native P50 s | Native P95 s | Speedup |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, py, nt, speedup in rows:
        if nt is None:
            lines.append(
                f"| {name} | {py['total_s']:.6f} | {py['avg_s']:.6f} | {py['p50_s']:.6f} | {py['p95_s']:.6f} | n/a | n/a | n/a | n/a | n/a |"
            )
        else:
            lines.append(
                f"| {name} | {py['total_s']:.6f} | {py['avg_s']:.6f} | {py['p50_s']:.6f} | {py['p95_s']:.6f} | "
                f"{nt['total_s']:.6f} | {nt['avg_s']:.6f} | {nt['p50_s']:.6f} | {nt['p95_s']:.6f} | {speedup:.2f} |"
            )
    peak_err = None
    if native_ok:
        py_peak, py_rms = python_backend.peak_rms(stereo)
        nt_peak, nt_rms = native_backend.peak_rms(stereo)
        peak_err = max(abs(py_peak - nt_peak), abs(py_rms - nt_rms))
    lines += [
        "",
        f"- Peak/RMS absolute error, Python vs native, on the 1 s stereo tone: {peak_err if peak_err is not None else 'n/a'}",
        "",
        "## Batch analysis",
        "",
        "Disk time and DSP time are reported separately. Each file is a 0.05 s WAV.",
        "",
        "| Files | Disk write s | Decode s | Python DSP s | Native DSP s | Python files/s | Native files/s |",
        "| ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for item in batch_notes:
        if "error" in item:
            lines.append(f"| {item['count']} | error: {item['error']} | | | | | |")
            continue
        py_thr = item["count"] / item["dsp_python_s"] if item["dsp_python_s"] else 0.0
        nt_thr = (
            item["count"] / item["dsp_native_s"]
            if item["dsp_native_s"]
            else 0.0
        )
        nt_dsp = f"{item['dsp_native_s']:.6f}" if item["dsp_native_s"] is not None else "n/a"
        nt_rate = f"{nt_thr:.2f}" if item["dsp_native_s"] else "n/a"
        lines.append(
            f"| {item['count']} | {item['disk_write_s']:.6f} | {item['decode_s']:.6f} | "
            f"{item['dsp_python_s']:.6f} | {nt_dsp} | {py_thr:.2f} | {nt_rate} |"
        )
    skipped = [n for n in (10, 100, 1000, 10000) if n > requested]
    if skipped:
        lines += ["", f"Scales not run in this invocation: {skipped}. Re-run with a larger `--files` value if the machine can hold them."]
    lines += [
        "",
        "## Limits",
        "",
        "- One machine and one process. Do not treat these numbers as cross-platform performance.",
        "- Native loudness and true peak are approximations, not certified meters.",
        "- Batch files are short generated WAV files, not a production library.",
        "",
    ]
    return "\n".join(lines)
