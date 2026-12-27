"""DSP package: V7-compatible exports plus backend selection."""
from __future__ import annotations

from audioqa.dsp.backend import active_backend, backend_status, reload_backend, select_backend
from audioqa.dsp.legacy import (
    CLIP_LEVEL,
    SILENCE_FRAME_S,
    SILENCE_RMS,
    bit_depth_of,
    dbfs,
    ensure_2d,
    pcm_sha256,
    sha256_file,
    subtype_for_bit_depth,
)

_EXPORTS = (
    "peak_rms",
    "clipped_fraction",
    "flat_top_fraction",
    "frame_rms",
    "edge_silence",
    "noise_floor_and_snr",
    "hum_candidates",
    "k_weight_approx",
    "integrated_loudness_lufs",
    "spectral_floor_db",
    "spectral_flatness",
    "loop_seam_metrics",
    "dc_offset",
    "remove_dc",
    "true_peak",
    "phase_correlation",
    "fade_in_out",
    "spectrum_magnitude",
    "channel_rms",
    "resample",
    "apply_gain",
    "normalize_peak",
    "normalize_loudness",
    "notch_hum",
    "reduce_noise",
    "trim_silence",
    "soften_clipped",
    "convert_channels",
    "fix_loop_seam",
)


def __getattr__(name: str):
    if name in _EXPORTS:
        return getattr(active_backend(), name)
    raise AttributeError(f"module 'audioqa.dsp' has no attribute {name!r}")


def __dir__():
    return sorted(set(globals()) | set(_EXPORTS) | {"backend_status", "select_backend", "reload_backend", "active_backend"})


__all__ = [
    "CLIP_LEVEL",
    "SILENCE_FRAME_S",
    "SILENCE_RMS",
    "backend_status",
    "select_backend",
    "reload_backend",
    "active_backend",
    "bit_depth_of",
    "dbfs",
    "ensure_2d",
    "pcm_sha256",
    "sha256_file",
    "subtype_for_bit_depth",
    *_EXPORTS,
]
