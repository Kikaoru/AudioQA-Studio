"""Loop seam measurement, zero-crossing search, and recommended boundaries."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from audioqa.dsp import ensure_2d, fix_loop_seam, loop_seam_metrics, spectrum_magnitude
from audioqa.io import load_audio, write_audio


def search_zero_crossings(samples: np.ndarray, start: int, end: int, limit: int = 12) -> list[int]:
    audio = ensure_2d(samples)
    mono = np.mean(audio, axis=1)
    start = max(1, start)
    end = min(len(mono) - 1, end)
    hits: list[int] = []
    for index in range(start, end):
        if mono[index - 1] == 0 or mono[index - 1] * mono[index] < 0:
            hits.append(index)
            if len(hits) >= limit:
                break
    return hits


def recommend_loop_bounds(samples: np.ndarray, rate: int) -> dict:
    audio = ensure_2d(samples)
    n = len(audio)
    if n < 16:
        return {"start": 0, "end": max(0, n - 1), "start_s": 0.0, "end_s": 0.0}
    window = max(8, int(rate * 0.02))
    start_hits = search_zero_crossings(audio, 1, min(n - 2, window * 4), limit=8)
    end_hits = search_zero_crossings(audio, max(2, n - window * 4), n - 1, limit=8)
    start = start_hits[0] if start_hits else 0
    end = end_hits[-1] if end_hits else n - 1
    if end <= start:
        start, end = 0, n - 1
    return {
        "start": int(start),
        "end": int(end),
        "start_s": start / float(rate),
        "end_s": end / float(rate),
        "start_zero_crossings": start_hits,
        "end_zero_crossings": end_hits,
    }


def _spectrum_diff(samples: np.ndarray, rate: int, start: int, end: int, window_ms: float = 40.0) -> float:
    audio = ensure_2d(samples)
    width = max(32, int(rate * window_ms / 1000.0))
    start = max(0, min(start, len(audio) - 1))
    end = max(start + 1, min(end, len(audio)))
    head = audio[start:min(len(audio), start + width)]
    tail = audio[max(0, end - width):end]
    if len(head) < 16 or len(tail) < 16:
        return 0.0
    _f1, mag_head = spectrum_magnitude(head, rate)
    _f2, mag_tail = spectrum_magnitude(tail, rate)
    n = min(len(mag_head), len(mag_tail))
    if n == 0:
        return 0.0
    a = mag_head[:n]
    b = mag_tail[:n]
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom < 1e-12:
        return 0.0
    corr = float(np.dot(a, b) / denom)
    return float(max(0.0, 1.0 - corr))


def analyze_loop(
    path: Path,
    *,
    start_s: float | None = None,
    end_s: float | None = None,
    spec: dict | None = None,
) -> dict:
    samples, rate, meta = load_audio(path)
    n = len(samples)
    start = 0 if start_s is None else int(max(0, min(n - 2, round(start_s * rate))))
    end = n if end_s is None else int(max(start + 2, min(n, round(end_s * rate))))
    region = samples[start:end]
    jump, continuity = loop_seam_metrics(region, rate)
    slope_end = region[-1] - region[-2]
    slope_start = region[1] - region[0]
    slope_change = float(np.max(np.abs(slope_start - slope_end)))
    spectrum_delta = _spectrum_diff(samples, rate, start, end)
    recommended = recommend_loop_bounds(region, rate)
    recommended["start"] += start
    recommended["end"] += start
    recommended["start_s"] = recommended["start"] / float(rate)
    recommended["end_s"] = recommended["end"] / float(rate)
    rules = (spec or {}).get("loops", {})
    max_jump = float(rules.get("max_seam_jump", 0.08))
    min_corr = float(rules.get("min_seam_corr", 0.15))
    severity = "pass"
    if jump > max_jump or continuity < min_corr:
        severity = "warning"
    return {
        "path": str(path),
        "sample_rate": rate,
        "channels": int(samples.shape[1]),
        "frames": n,
        "duration_s": meta.get("duration_s"),
        "loop_start": start,
        "loop_end": end,
        "loop_start_s": start / float(rate),
        "loop_end_s": end / float(rate),
        "amplitude_discontinuity": jump,
        "slope_change": slope_change,
        "continuity": continuity,
        "spectrum_difference": spectrum_delta,
        "threshold_jump": max_jump,
        "threshold_continuity": min_corr,
        "severity": severity,
        "recommended": recommended,
        "zero_crossings_start": search_zero_crossings(samples, max(1, start), min(n - 1, start + int(rate * 0.05))),
        "zero_crossings_end": search_zero_crossings(samples, max(1, end - int(rate * 0.05)), min(n - 1, end)),
    }


def render_loop_repair(
    path: Path,
    output: Path,
    *,
    start_s: float | None = None,
    end_s: float | None = None,
    crossfade_ms: float = 30.0,
    bit_depth: int = 16,
) -> dict:
    samples, rate, _meta = load_audio(path)
    n = len(samples)
    start = 0 if start_s is None else int(max(0, min(n - 2, round(start_s * rate))))
    end = n if end_s is None else int(max(start + 2, min(n, round(end_s * rate))))
    region = samples[start:end]
    repaired = fix_loop_seam(region, rate, crossfade_ms)
    write_audio(output, repaired, rate, bit_depth=bit_depth)
    after = analyze_loop(output, spec=None)
    before = analyze_loop(path, start_s=start / rate, end_s=end / rate)
    return {
        "source": str(path),
        "output": str(output),
        "crossfade_ms": crossfade_ms,
        "before": before,
        "after": after,
    }
