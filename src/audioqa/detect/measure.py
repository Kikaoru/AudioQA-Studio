"""单文件测量。检测器只消费这里产出的指标。"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from audioqa.dsp import (
    channel_rms,
    clipped_fraction,
    dbfs,
    edge_silence,
    flat_top_fraction,
    hum_candidates,
    integrated_loudness_lufs,
    loop_seam_metrics,
    noise_floor_and_snr,
    spectral_flatness,
    spectral_floor_db,
    pcm_sha256,
    peak_rms,
)
from audioqa.io import load_audio, relative_to_root
from audioqa.models import FileMetrics
from audioqa.spec import category_for, is_loop_candidate


def measure_file(path: Path, root: Path, spec: dict) -> tuple[FileMetrics, np.ndarray | None]:
    relative = relative_to_root(path, root)
    metrics = FileMetrics(
        path=str(path),
        relative_path=relative,
        readable=False,
        category=category_for(relative, spec),
        loop_candidate=is_loop_candidate(relative, spec),
    )
    try:
        samples, rate, meta = load_audio(path)
    except Exception as error:
        metrics.error = str(error)
        metrics.file_bytes = path.stat().st_size if path.exists() else None
        return metrics, None

    peak, rms = peak_rms(samples)
    clip_level = float(spec.get("clipping", {}).get("sample_threshold", 0.999))
    silence_thr = float(spec.get("silence", {}).get("threshold_rms", 0.0015))
    lead, trail, internal, silent = edge_silence(samples, rate, silence_thr)
    floor, snr = noise_floor_and_snr(samples, rate)
    hum_limit = float(spec.get("noise", {}).get("hum_band_fraction", 0.12))
    # 长文件只取前段做频谱，控制批量扫描成本。
    spectrum_span = samples[: min(len(samples), rate * 8)]
    hums, ratios = hum_candidates(spectrum_span, rate, hum_limit)
    jump, corr = loop_seam_metrics(samples, rate)
    metrics.readable = True
    metrics.format = meta["format"]
    metrics.subtype = meta["subtype"]
    metrics.sample_rate = meta["sample_rate"]
    metrics.bit_depth = meta["bit_depth"]
    metrics.channels = meta["channels"]
    metrics.frames = meta["frames"]
    metrics.duration_s = meta["duration_s"]
    metrics.file_bytes = meta["file_bytes"]
    metrics.decoded_bytes = meta["decoded_bytes"]
    metrics.peak = peak
    metrics.rms = rms
    metrics.rms_dbfs = dbfs(rms)
    metrics.loudness_lufs = integrated_loudness_lufs(samples, rate)
    metrics.clipped_fraction = clipped_fraction(samples, clip_level)
    metrics.flat_top_fraction = flat_top_fraction(samples)
    metrics.silent_frame_fraction = silent
    metrics.leading_silence_s = lead
    metrics.trailing_silence_s = trail
    metrics.longest_internal_silence_s = internal
    metrics.noise_floor_dbfs = floor
    metrics.snr_db = snr
    metrics.spectral_flatness = spectral_flatness(spectrum_span, rate)
    metrics.spectral_floor_db = spectral_floor_db(spectrum_span, rate)
    metrics.hum_hz = hums
    metrics.hum_ratios = ratios
    metrics.loop_seam_jump = jump
    metrics.loop_seam_corr = corr
    metrics.channel_rms = channel_rms(samples)
    metrics.sha256 = meta["sha256"]
    metrics.pcm_sha256 = pcm_sha256(samples, rate)
    return metrics, samples
