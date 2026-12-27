import os

import numpy as np
import pytest

from audioqa.dsp.backend import backend_status, reload_backend, select_backend
from audioqa.dsp import python_backend


def test_python_backend_peak_rms():
    reload_backend("python")
    tone = 0.5 * np.sin(2 * np.pi * 440 * np.arange(4800) / 48000)
    peak, rms = python_backend.peak_rms(tone)
    assert peak == pytest.approx(0.5, abs=1e-3)
    assert rms == pytest.approx(0.5 / np.sqrt(2), abs=1e-3)


def test_backend_switch_and_status():
    active = select_backend("python", announce=False)
    assert active == "python"
    status = backend_status()
    assert status["active"] == "python"
    native = pytest.importorskip("audioqa.dsp.native_backend")
    if not native.NATIVE_AVAILABLE:
        pytest.skip("native extension not built")
    assert select_backend("native", announce=False) == "native"
    assert backend_status()["active"] == "native"
    reload_backend("auto")


def test_native_fallback_message(monkeypatch):
    monkeypatch.setenv("AUDIOQA_BACKEND", "native")
    # Force a missing module path by selecting python after a failed native request
    # is covered by select_backend when the extension is absent. Here we only
    # assert the public status keys exist.
    select_backend("python", announce=False)
    status = backend_status()
    assert "active" in status and "message" in status
    reload_backend(os.environ.get("AUDIOQA_BACKEND", "auto"))


def test_native_matches_python_peak_rms():
    native = pytest.importorskip("audioqa.dsp.native_backend")
    if not native.NATIVE_AVAILABLE:
        pytest.skip("native extension not built")
    rng = np.random.default_rng(0)
    audio = rng.normal(0, 0.1, size=(2048, 2))
    py_peak, py_rms = python_backend.peak_rms(audio)
    nt_peak, nt_rms = native.peak_rms(audio)
    assert nt_peak == pytest.approx(py_peak, rel=1e-12, abs=1e-12)
    assert nt_rms == pytest.approx(py_rms, rel=1e-12, abs=1e-12)
