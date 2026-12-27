import os
from pathlib import Path

# Headless CI and local GUI tests must set this before PySide6 loads Qt platform plugins.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
import soundfile as sf

from audioqa.spec import load_spec


@pytest.fixture
def spec():
    data = load_spec()
    data["loudness"]["tolerance_lu"] = 20.0
    data["loudness"]["library_spread_lu"] = 30.0
    data["noise"]["min_snr_db"] = 12.0
    data["loops"]["min_seam_corr"] = 0.35
    return data


@pytest.fixture
def library(tmp_path: Path) -> Path:
    root = tmp_path / "library"
    (root / "sfx").mkdir(parents=True)
    (root / "music").mkdir(parents=True)
    return root


def write_wav(path: Path, audio: np.ndarray, rate: int, subtype: str = "PCM_16") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, audio, rate, subtype=subtype)
    return path


def sine(rate: int, duration: float, freq: float = 440.0, amp: float = 0.2, channels: int = 1) -> np.ndarray:
    t = np.arange(int(rate * duration)) / rate
    wave = amp * np.sin(2 * np.pi * freq * t)
    if channels == 1:
        return wave.astype(np.float64)
    return np.column_stack([wave] * channels).astype(np.float64)
