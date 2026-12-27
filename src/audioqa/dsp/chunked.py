"""Chunked offline processing helpers.

These functions split long buffers into overlapping or contiguous blocks.
They are offline/streaming preparation, not a real-time audio engine.
"""
from __future__ import annotations

from collections.abc import Callable, Iterator

import numpy as np

from audioqa.dsp.legacy import ensure_2d


def iter_chunks(samples: np.ndarray, chunk_frames: int, hop_frames: int | None = None) -> Iterator[tuple[int, np.ndarray]]:
    audio = ensure_2d(samples)
    if chunk_frames <= 0:
        raise ValueError("chunk_frames must be positive")
    hop = chunk_frames if hop_frames is None else hop_frames
    if hop <= 0:
        raise ValueError("hop_frames must be positive")
    if len(audio) == 0:
        yield 0, audio
        return
    start = 0
    while start < len(audio):
        yield start, audio[start:start + chunk_frames]
        if start + chunk_frames >= len(audio):
            break
        start += hop


def process_chunks(
    samples: np.ndarray,
    chunk_frames: int,
    processor: Callable[[np.ndarray], np.ndarray],
    *,
    cancel: Callable[[], bool] | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> np.ndarray:
    audio = ensure_2d(samples)
    pieces: list[np.ndarray] = []
    total = max(1, (len(audio) + chunk_frames - 1) // chunk_frames)
    done = 0
    for _start, chunk in iter_chunks(audio, chunk_frames):
        if cancel and cancel():
            raise RuntimeError("cancelled")
        pieces.append(ensure_2d(processor(chunk)))
        done += 1
        if progress:
            progress(done, total)
    if not pieces:
        return audio
    return np.concatenate(pieces, axis=0)


def peak_rms_chunked(samples: np.ndarray, chunk_frames: int = 65536) -> tuple[float, float]:
    audio = ensure_2d(samples)
    if audio.size == 0:
        return 0.0, 0.0
    peak = 0.0
    acc = 0.0
    count = 0
    for _start, chunk in iter_chunks(audio, chunk_frames):
        peak = max(peak, float(np.max(np.abs(chunk))) if chunk.size else 0.0)
        acc += float(np.sum(chunk ** 2))
        count += int(chunk.size)
    rms = float(np.sqrt(acc / count)) if count else 0.0
    return peak, rms
