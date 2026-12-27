import numpy as np
import pytest

from audioqa.dsp import python_backend

native = pytest.importorskip("audioqa.dsp.native_backend")
pytestmark = pytest.mark.skipif(not native.NATIVE_AVAILABLE, reason="native extension not built")


def _tone(freq=440.0, seconds=0.25, rate=48000, amp=0.4, channels=1):
    t = np.arange(int(rate * seconds)) / rate
    mono = amp * np.sin(2 * np.pi * freq * t)
    if channels == 1:
        return mono
    return np.stack([mono] * channels, axis=1)


def test_dc_clip_zcr_crest():
    audio = _tone() + 0.05
    py_dc, _ = python_backend.dc_offset(audio)
    nt_dc, _ = native.dc_offset(audio)
    assert nt_dc == pytest.approx(py_dc, abs=1e-12)
    clipped = np.clip(_tone(amp=1.2), -1.0, 1.0)
    assert native.clipped_fraction(clipped) == pytest.approx(python_backend.clipped_fraction(clipped), abs=1e-12)


def test_phase_and_balance_inverted_stereo():
    left = _tone()
    stereo = np.stack([left, -left], axis=1)
    assert native.phase_correlation(stereo) == pytest.approx(-1.0, abs=1e-9)
    assert python_backend.phase_correlation(stereo) == pytest.approx(-1.0, abs=1e-6)


def test_hum_detects_50hz():
    rate = 48000
    t = np.arange(rate) / rate
    audio = 0.4 * np.sin(2 * np.pi * 50 * t)
    hz, ratios = native.hum_candidates(audio, rate, 0.05)
    assert 50 in hz
    assert ratios["50"] > ratios["60"]


def test_silence_and_loop_seam():
    rate = 48000
    silence = np.zeros(rate // 2)
    lead, trail, _internal, fraction = native.edge_silence(silence, rate)
    assert fraction == pytest.approx(1.0)
    assert lead > 0 and trail > 0
    tone = _tone(seconds=0.2)
    jump, continuity = native.loop_seam_metrics(tone, rate)
    py_jump, py_cont = python_backend.loop_seam_metrics(tone, rate)
    assert jump == pytest.approx(py_jump, abs=1e-12)
    assert continuity == pytest.approx(py_cont, abs=1e-12)


def test_empty_and_short_inputs():
    empty = np.zeros((0, 1))
    assert native.peak_rms(empty) == (0.0, 0.0)
    short = np.array([0.1, -0.1, 0.05])
    assert native.true_peak(short) == pytest.approx(0.1)
    assert native.phase_correlation(short) is None


def test_nan_rejected():
    audio = _tone()
    audio[3] = np.nan
    with pytest.raises(ValueError):
        native.peak_rms(audio)


def test_illegal_sample_rate():
    with pytest.raises(ValueError):
        native.integrated_loudness_lufs(_tone(), 10)
