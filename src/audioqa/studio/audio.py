"""Waveform sampling and local playback helpers."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from audioqa.io import load_audio

try:
    from PySide6.QtCore import QUrl
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
    HAS_MULTIMEDIA = True
except Exception:
    HAS_MULTIMEDIA = False
    QUrl = None
    QAudioOutput = None
    QMediaPlayer = None


def waveform_peaks(path: Path, buckets: int = 480) -> np.ndarray:
    samples, _rate, _meta = load_audio(path)
    mono = samples.mean(axis=1) if samples.ndim == 2 else samples
    if mono.size == 0:
        return np.zeros(buckets, dtype=np.float64)
    buckets = max(8, buckets)
    edges = np.linspace(0, mono.size, buckets + 1, dtype=int)
    peaks = np.zeros(buckets, dtype=np.float64)
    for index in range(buckets):
        start, end = int(edges[index]), int(edges[index + 1])
        if end <= start:
            peaks[index] = abs(float(mono[min(start, mono.size - 1)]))
        else:
            peaks[index] = float(np.max(np.abs(mono[start:end])))
    return peaks


class Player:
    def __init__(self) -> None:
        self._player = None
        self._output = None
        if HAS_MULTIMEDIA:
            try:
                self._player = QMediaPlayer()
                self._output = QAudioOutput()
                self._player.setAudioOutput(self._output)
            except Exception:
                self._player = None
                self._output = None

    @property
    def available(self) -> bool:
        return self._player is not None

    def play(self, path: Path) -> bool:
        if self._player is None:
            return False
        self._player.stop()
        self._player.setSource(QUrl.fromLocalFile(str(Path(path).resolve())))
        self._player.play()
        return True

    def stop(self) -> None:
        if self._player is not None:
            self._player.stop()
