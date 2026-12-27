import math

import numpy as np
import pytest
import soundfile as sf

from audioqa.dsp import python_backend
from audioqa.dsp.backend import reload_backend
from audioqa.detect.measure import measure_file
from audioqa.spec import load_spec

native = pytest.importorskip("audioqa.dsp.native_backend")


def _signals(rate=48000):
    t = np.arange(rate // 2) / rate
    rng = np.random.default_rng(1)
    return {
        "sine": 0.4 * np.sin(2 * np.pi * 440 * t),
        "square": 0.3 * np.sign(np.sin(2 * np.pi * 220 * t)),
        "chirp": 0.3 * np.sin(2 * np.pi * (200 + 800 * t) * t),
        "white": 0.1 * rng.normal(size=t.size),
        "impulse": np.eye(1, t.size, 10).ravel(),
        "dc": np.full(t.size, 0.2),
        "clipped": np.clip(1.4 * np.sin(2 * np.pi * 330 * t), -1, 1),
        "hum50": 0.3 * np.sin(2 * np.pi * 50 * t),
        "hum60": 0.3 * np.sin(2 * np.pi * 60 * t),
        "silence": np.zeros(t.size),
        "loop_jump": np.concatenate([0.2 * np.sin(2 * np.pi * 100 * t[:-1]), [0.9]]),
    }


def _errors(a, b):
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    abs_err = float(np.max(np.abs(a - b))) if a.size else 0.0
    denom = float(np.max(np.abs(a))) if a.size else 0.0
    rel = abs_err / denom if denom > 1e-12 else abs_err
    mse = float(np.mean((a - b) ** 2)) if a.size else 0.0
    signal = float(np.mean(a ** 2)) if a.size else 0.0
    snr = 10 * math.log10(signal / mse) if mse > 0 and signal > 0 else 240.0
    return abs_err, rel, mse, snr


@pytest.mark.skipif(not native.NATIVE_AVAILABLE, reason="native extension not built")
@pytest.mark.parametrize("name", list(_signals()))
def test_peak_rms_parity(name):
    audio = _signals()[name]
    py_peak, py_rms = python_backend.peak_rms(audio)
    nt_peak, nt_rms = native.peak_rms(audio)
    assert nt_peak == pytest.approx(py_peak, abs=1e-12)
    assert nt_rms == pytest.approx(py_rms, abs=1e-12)


@pytest.mark.skipif(not native.NATIVE_AVAILABLE, reason="native extension not built")
def test_remove_dc_error_metrics():
    audio = _signals()["dc"]
    py = python_backend.remove_dc(audio)
    nt = native.remove_dc(audio)
    abs_err, rel, mse, snr = _errors(py, nt)
    # After DC removal both backends are near silence, so SNR is not meaningful.
    assert abs_err < 1e-12
    assert mse < 1e-20
    assert rel < 1e-9
    assert snr == snr  # recorded for the accuracy helper; not a pass threshold here


@pytest.mark.skipif(not native.NATIVE_AVAILABLE, reason="native extension not built")
def test_inverted_stereo_and_short_edges():
    left = _signals()["sine"]
    stereo = np.stack([left, -left], axis=1)
    assert native.phase_correlation(stereo) == pytest.approx(-1.0, abs=1e-9)
    assert native.peak_rms(np.zeros(0)) == (0.0, 0.0)
    assert native.peak_rms(np.zeros(16)) == (0.0, 0.0)


def test_illegal_cutoff_and_rate():
    audio = _signals()["sine"].reshape(-1, 1)
    if native.NATIVE_AVAILABLE:
        with pytest.raises(Exception):
            native.apply_filter(audio, 48000, "lowpass", 0.0)
        with pytest.raises(ValueError):
            native.resample(audio, 10, 48000)


def test_corrupt_file_measure(tmp_path):
    path = tmp_path / "bad.wav"
    path.write_bytes(b"not a wav")
    metrics, samples = measure_file(path, tmp_path, load_spec(None))
    assert metrics.readable is False
    assert samples is None


def test_multichannel_and_large_chunk(tmp_path):
    rate = 48000
    frames = rate * 2
    t = np.arange(frames) / rate
    audio = np.stack([0.2 * np.sin(2 * np.pi * 440 * t), 0.1 * np.sin(2 * np.pi * 660 * t)], axis=1)
    path = tmp_path / "multi.wav"
    sf.write(path, audio, rate)
    reload_backend("python")
    metrics, _ = measure_file(path, tmp_path, load_spec(None))
    assert metrics.channels == 2
    assert metrics.peak > 0.1
    if native.NATIVE_AVAILABLE:
        reload_backend("native")
        native_metrics, _ = measure_file(path, tmp_path, load_spec(None))
        assert native_metrics.peak == pytest.approx(metrics.peak, abs=1e-6)
        reload_backend("auto")
