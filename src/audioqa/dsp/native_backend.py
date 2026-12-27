"""Native C++ DSP backend. Falls back per-call only for functions not yet in C++.

Functions implemented in C++ call the pybind11 module. Hashing, container
metadata, clip softening, and a few V7-only helpers stay on the Python
reference because they are not DSP kernels.
"""
from __future__ import annotations

import importlib
import math
import sys
from pathlib import Path

import numpy as np

from audioqa.dsp import python_backend as _py

NAME = "native"
NATIVE_AVAILABLE = False
LOAD_ERROR = ""
_native = None


def _candidate_paths() -> list[Path]:
    here = Path(__file__).resolve()
    repo = here.parents[3]
    return [
        here.parent,
        repo / "native" / "build",
        repo / "src" / "audioqa" / "dsp",
        Path.cwd() / "native" / "build",
    ]


def _load_native():
    global _native, NATIVE_AVAILABLE, LOAD_ERROR
    try:
        from audioqa.dsp import _native as module  # type: ignore

        _native = module
        NATIVE_AVAILABLE = True
        return module
    except Exception as first:
        LOAD_ERROR = str(first)
    for folder in _candidate_paths():
        if not folder.exists():
            continue
        path = str(folder)
        if path not in sys.path:
            sys.path.insert(0, path)
        try:
            module = importlib.import_module("_native")
            _native = module
            NATIVE_AVAILABLE = True
            LOAD_ERROR = ""
            return module
        except Exception as exc:
            LOAD_ERROR = str(exc)
    return None


_load_native()


def _require():
    if _native is None:
        raise RuntimeError(f"native DSP backend is not loaded: {LOAD_ERROR}")
    return _native


def _as_audio(samples: np.ndarray) -> np.ndarray:
    audio = np.asarray(samples, dtype=np.float64)
    if audio.ndim == 1:
        audio = audio.reshape(-1, 1)
    if audio.ndim != 2:
        raise ValueError("audio array must be 1-D or 2-D")
    if not np.isfinite(audio).all():
        raise ValueError("buffer contains NaN or Inf")
    return np.ascontiguousarray(audio)


def _map_error(exc: Exception) -> Exception:
    if isinstance(exc, (ValueError, RuntimeError)):
        return exc
    return ValueError(str(exc))


# Non-DSP helpers stay on the Python reference.
sha256_file = _py.sha256_file
pcm_sha256 = _py.pcm_sha256
ensure_2d = _py.ensure_2d
dbfs = _py.dbfs
flat_top_fraction = _py.flat_top_fraction
frame_rms = _py.frame_rms
k_weight_approx = _py.k_weight_approx
spectral_flatness = _py.spectral_flatness
soften_clipped = _py.soften_clipped
bit_depth_of = _py.bit_depth_of
subtype_for_bit_depth = _py.subtype_for_bit_depth
SILENCE_FRAME_S = _py.SILENCE_FRAME_S
SILENCE_RMS = _py.SILENCE_RMS
CLIP_LEVEL = _py.CLIP_LEVEL


def peak_rms(samples: np.ndarray) -> tuple[float, float]:
    native = _require()
    audio = _as_audio(samples)
    if audio.size == 0:
        return 0.0, 0.0
    try:
        result = native.peak_rms(audio)
    except Exception as exc:
        raise _map_error(exc) from exc
    return float(result.peak), float(result.rms)


def clipped_fraction(samples: np.ndarray, threshold: float = CLIP_LEVEL) -> float:
    native = _require()
    audio = _as_audio(samples)
    if audio.size == 0:
        return 0.0
    try:
        return float(native.clipped_fraction(audio, float(threshold)))
    except Exception as exc:
        raise _map_error(exc) from exc


def dc_offset(samples: np.ndarray) -> tuple[float, float]:
    native = _require()
    audio = _as_audio(samples)
    if audio.size == 0:
        return 0.0, -240.0
    try:
        value = float(native.dc_offset(audio))
    except Exception as exc:
        raise _map_error(exc) from exc
    return value, dbfs(value)


def true_peak(samples: np.ndarray, oversample: int = 4) -> float:
    native = _require()
    audio = _as_audio(samples)
    if audio.size == 0:
        return 0.0
    try:
        return float(native.true_peak(audio, int(oversample)))
    except Exception as exc:
        raise _map_error(exc) from exc


def phase_correlation(samples: np.ndarray) -> float | None:
    audio = _as_audio(samples)
    if audio.shape[1] < 2 or len(audio) < 8:
        return None
    native = _require()
    try:
        value = float(native.phase_correlation(audio))
    except Exception as exc:
        raise _map_error(exc) from exc
    if not math.isfinite(value):
        return 0.0
    return value


def channel_rms(samples: np.ndarray) -> list[float]:
    audio = _as_audio(samples)
    native = _require()
    if hasattr(native, "channel_rms"):
        try:
            return [float(v) for v in native.channel_rms(audio)]
        except Exception as exc:
            raise _map_error(exc) from exc
    return _py.channel_rms(audio)


def edge_silence(samples: np.ndarray, rate: int, threshold: float = SILENCE_RMS):
    native = _require()
    audio = _as_audio(samples)
    if hasattr(native, "edge_silence"):
        try:
            lead, trail, longest, fraction = native.edge_silence(audio, int(rate), float(threshold))
            return float(lead), float(trail), float(longest), float(fraction)
        except Exception as exc:
            raise _map_error(exc) from exc
    return _py.edge_silence(audio, rate, threshold)


def noise_floor_and_snr(samples: np.ndarray, rate: int) -> tuple[float, float]:
    native = _require()
    audio = _as_audio(samples)
    try:
        floor = float(native.noise_floor_dbfs(audio, int(rate)))
    except Exception as exc:
        raise _map_error(exc) from exc
    _py_floor, snr = _py.noise_floor_and_snr(audio, rate)
    # Keep V7 SNR definition (90th percentile vs 10th) for detector compatibility.
    return floor, snr


def hum_candidates(samples: np.ndarray, rate: int, band_fraction: float = 0.12):
    native = _require()
    audio = _as_audio(samples)
    if len(audio) < 64:
        return [], {"50": 0.0, "60": 0.0}
    try:
        hz, ratio_50, ratio_60 = native.hum_candidates(audio, int(rate), float(band_fraction))
    except Exception as exc:
        raise _map_error(exc) from exc
    return [int(v) for v in hz], {"50": float(ratio_50), "60": float(ratio_60)}


def integrated_loudness_lufs(samples: np.ndarray, rate: int) -> float:
    native = _require()
    audio = _as_audio(samples)
    try:
        return float(native.integrated_loudness_lufs(audio, int(rate)))
    except Exception as exc:
        raise _map_error(exc) from exc


def spectral_floor_db(samples: np.ndarray, rate: int) -> float:
    native = _require()
    audio = _as_audio(samples)
    try:
        _centroid, _bandwidth, floor = native.spectrum_stats(audio, int(rate))
    except Exception as exc:
        raise _map_error(exc) from exc
    return float(floor)


def loop_seam_metrics(samples: np.ndarray, rate: int, window_ms: float = 40.0):
    del rate, window_ms
    native = _require()
    audio = _as_audio(samples)
    try:
        jump, continuity = native.loop_seam(audio)
    except Exception as exc:
        raise _map_error(exc) from exc
    return float(jump), float(continuity)


def spectrum_magnitude(samples: np.ndarray, rate: int, n_fft: int = 2048):
    audio = _as_audio(samples)
    if audio.size == 0:
        return np.zeros(0), np.zeros(0)
    native = _require()
    mono = np.mean(audio, axis=1)
    n_fft = min(n_fft, max(64, int(2 ** math.floor(math.log2(max(64, mono.size))))))
    window = np.hanning(min(n_fft, mono.size))
    frame = np.zeros(n_fft, dtype=np.float64)
    frame[: len(window)] = mono[: len(window)] * window
    try:
        mag = np.asarray(native.rfft_magnitude(frame), dtype=np.float64)
    except Exception as exc:
        raise _map_error(exc) from exc
    freq = np.fft.rfftfreq(n_fft, 1.0 / rate)
    if mag.size != freq.size:
        mag = mag[: freq.size]
    return freq, mag


def remove_dc(samples: np.ndarray) -> np.ndarray:
    native = _require()
    audio = _as_audio(samples)
    try:
        return np.asarray(native.remove_dc(audio), dtype=np.float64)
    except Exception as exc:
        raise _map_error(exc) from exc


def resample(samples: np.ndarray, source_rate: int, target_rate: int, quality: str = "balanced") -> np.ndarray:
    audio = _as_audio(samples)
    if source_rate == target_rate:
        return audio
    native = _require()
    try:
        return np.asarray(native.resample(audio, int(source_rate), int(target_rate), quality), dtype=np.float64)
    except Exception as exc:
        raise _map_error(exc) from exc


def apply_gain(samples: np.ndarray, gain_db: float, peak_ceiling: float = 0.99) -> np.ndarray:
    native = _require()
    audio = _as_audio(samples)
    try:
        return np.asarray(native.apply_gain(audio, float(gain_db), float(peak_ceiling)), dtype=np.float64)
    except Exception as exc:
        raise _map_error(exc) from exc


def normalize_peak(samples: np.ndarray, target_peak: float) -> np.ndarray:
    native = _require()
    audio = _as_audio(samples)
    try:
        return np.asarray(native.normalize_peak(audio, float(target_peak)), dtype=np.float64)
    except Exception as exc:
        raise _map_error(exc) from exc


def normalize_loudness(samples: np.ndarray, rate: int, target_lufs: float, peak_dbfs: float = -1.0) -> np.ndarray:
    native = _require()
    audio = _as_audio(samples)
    try:
        return np.asarray(
            native.normalize_loudness(audio, int(rate), float(target_lufs), float(peak_dbfs)),
            dtype=np.float64,
        )
    except Exception as exc:
        raise _map_error(exc) from exc


def notch_hum(samples: np.ndarray, rate: int, hz: float) -> np.ndarray:
    audio = _as_audio(samples)
    if hz not in (50.0, 60.0) and int(hz) not in (50, 60):
        raise ValueError("仅支持 50/60 Hz 陷波")
    if len(audio) < 64:
        raise ValueError("样本过少，无法做陷波")
    native = _require()
    try:
        return np.asarray(native.notch_hum(audio, int(rate), float(hz)), dtype=np.float64)
    except Exception as exc:
        raise _map_error(exc) from exc


def reduce_noise(samples: np.ndarray, rate: int, strength: float = 0.6) -> np.ndarray:
    native = _require()
    audio = _as_audio(samples)
    try:
        return np.asarray(native.reduce_noise(audio, int(rate), float(strength)), dtype=np.float64)
    except Exception as exc:
        raise _map_error(exc) from exc


def trim_silence(samples: np.ndarray, rate: int, *, internal: bool, threshold: float = SILENCE_RMS) -> np.ndarray:
    # Internal-gap trimming is still the V7 Python algorithm so detector/repair
    # behavior stays compatible. Edge-only trim can use native later.
    return _py.trim_silence(samples, rate, internal=internal, threshold=threshold)


def convert_channels(samples: np.ndarray, target_channels: int) -> np.ndarray:
    native = _require()
    audio = _as_audio(samples)
    try:
        return np.asarray(native.convert_channels(audio, int(target_channels)), dtype=np.float64)
    except Exception as exc:
        raise _map_error(exc) from exc


def fade_in_out(samples: np.ndarray, rate: int, fade_in_ms: float = 8.0, fade_out_ms: float = 12.0) -> np.ndarray:
    native = _require()
    audio = _as_audio(samples)
    try:
        return np.asarray(native.fade_in_out(audio, int(rate), float(fade_in_ms), float(fade_out_ms)), dtype=np.float64)
    except Exception as exc:
        raise _map_error(exc) from exc


def fix_loop_seam(samples: np.ndarray, rate: int, crossfade_ms: float = 30.0) -> np.ndarray:
    native = _require()
    audio = _as_audio(samples)
    try:
        return np.asarray(native.fix_loop_seam(audio, int(rate), float(crossfade_ms)), dtype=np.float64)
    except Exception as exc:
        raise _map_error(exc) from exc


def apply_filter(samples: np.ndarray, rate: int, kind: str, freq: float, q: float = 0.707, gain_db: float = 0.0) -> np.ndarray:
    native = _require()
    audio = _as_audio(samples)
    try:
        return np.asarray(native.apply_filter(audio, int(rate), kind, float(freq), float(q), float(gain_db)), dtype=np.float64)
    except Exception as exc:
        raise _map_error(exc) from exc
