import numpy as np
import pytest

from audioqa.dsp import python_backend

native_mod = pytest.importorskip("audioqa.dsp._native")


def test_rfft_tone_bin():
    rate = 48000
    n = 4096
    bin_index = 32
    freq_hz = bin_index * rate / n
    t = np.arange(n) / rate
    tone = 0.5 * np.sin(2 * np.pi * freq_hz * t)
    mag = np.asarray(native_mod.rfft_magnitude(tone))
    peak_bin = int(np.argmax(mag[1:]) + 1)
    freq = peak_bin * rate / n
    assert peak_bin == bin_index
    assert abs(freq - freq_hz) < 1e-9
    # Unwindowed real FFT of a bin-centered sine: peak magnitude is N/2 * amplitude.
    assert mag[peak_bin] == pytest.approx(0.5 * n / 2, rel=0.02)


def test_stft_shape():
    audio = 0.2 * np.sin(2 * np.pi * 1000 * np.arange(4096) / 48000)
    spec = np.asarray(native_mod.stft_magnitude(audio, 1024, 256, "hann"))
    assert spec.ndim == 2
    assert spec.shape[1] == 513
    assert spec.shape[0] >= 1


def test_filter_rejects_nyquist():
    audio = np.zeros((256, 1))
    with pytest.raises(Exception):
        native_mod.apply_filter(audio, 48000, "lowpass", 30000.0, 0.707, 0.0)


def test_lowpass_attenuates_high_tone():
    rate = 48000
    t = np.arange(rate // 4) / rate
    high = 0.4 * np.sin(2 * np.pi * 8000 * t)
    filtered = np.asarray(native_mod.apply_filter(high.reshape(-1, 1), rate, "lowpass", 1000.0, 0.707, 0.0))
    assert float(np.max(np.abs(filtered[200:]))) < 0.1


def test_resample_length_and_tone():
    rate = 48000
    target = 24000
    t = np.arange(rate // 2) / rate
    tone = (0.3 * np.sin(2 * np.pi * 440 * t)).reshape(-1, 1)
    out = np.asarray(native_mod.resample(tone, rate, target, "balanced"))
    expected = int(round(len(tone) * target / rate))
    assert abs(len(out) - expected) <= 1
    spec = np.abs(np.fft.rfft(out[:, 0]))
    peak_bin = int(np.argmax(spec[1:]) + 1)
    freq = peak_bin * target / len(out)
    assert abs(freq - 440.0) < 20.0


def test_remove_dc_and_normalize():
    audio = (0.2 * np.sin(2 * np.pi * 220 * np.arange(2048) / 48000) + 0.15).reshape(-1, 1)
    cleaned = np.asarray(native_mod.remove_dc(audio))
    assert abs(float(np.mean(cleaned))) < 1e-12
    normed = np.asarray(native_mod.normalize_peak(cleaned, 0.5))
    assert float(np.max(np.abs(normed))) == pytest.approx(0.5, abs=1e-9)


def test_notch_reduces_hum():
    rate = 48000
    t = np.arange(rate // 2) / rate
    hum = (0.4 * np.sin(2 * np.pi * 50 * t)).reshape(-1, 1)
    filtered = np.asarray(native_mod.notch_hum(hum, rate, 50.0))
    assert float(np.sqrt(np.mean(filtered[2000:] ** 2))) < float(np.sqrt(np.mean(hum[2000:] ** 2)))


def test_python_repair_still_works():
    audio = 0.2 * np.sin(2 * np.pi * 330 * np.arange(4096) / 48000)
    cleaned = python_backend.remove_dc(audio + 0.1)
    assert abs(float(np.mean(cleaned))) < 1e-12
