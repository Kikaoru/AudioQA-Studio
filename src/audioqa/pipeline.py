"""High-level offline processing pipeline.

Decode stays in Python. DSP kernels go through the active backend.
This is offline batch processing, not a real-time path.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np

from audioqa.dsp import backend_status
from audioqa.dsp.legacy import ensure_2d
from audioqa.io import load_audio, write_audio
from audioqa.repair.ops import apply_operation


@dataclass
class PipelineStep:
    name: str
    operation: str
    params: dict = field(default_factory=dict)
    enabled: bool = True


@dataclass
class PipelineRecord:
    name: str
    status: str
    message: str = ""


class OfflinePipeline:
    def __init__(self) -> None:
        self.steps: list[PipelineStep] = []
        self.history: list[PipelineRecord] = []

    def add(self, step: PipelineStep) -> None:
        if not step.name or not step.operation:
            raise ValueError("pipeline step needs a name and operation")
        self.steps.append(step)

    def run(
        self,
        samples: np.ndarray,
        rate: int,
        *,
        cancel: Callable[[], bool] | None = None,
        progress: Callable[[int, int], None] | None = None,
    ) -> tuple[np.ndarray, int]:
        audio = ensure_2d(samples)
        out_rate = rate
        self.history = []
        total = max(1, len(self.steps))
        for index, step in enumerate(self.steps, start=1):
            if cancel and cancel():
                self.history.append(PipelineRecord(step.name, "cancelled"))
                raise RuntimeError("cancelled")
            if not step.enabled:
                self.history.append(PipelineRecord(step.name, "skipped"))
                continue
            try:
                audio, out_rate = apply_operation(audio, out_rate, step.operation, step.params)
            except Exception as exc:
                self.history.append(PipelineRecord(step.name, "error", str(exc)))
                raise
            self.history.append(PipelineRecord(step.name, "ok"))
            if progress:
                progress(index, total)
        return audio, out_rate

    def process_file(
        self,
        source: Path,
        destination: Path,
        *,
        confirm_overwrite: bool = False,
    ) -> dict:
        source = Path(source)
        destination = Path(destination)
        if destination.resolve() == source.resolve() and not confirm_overwrite:
            raise ValueError("refusing to overwrite the original file without confirmation")
        samples, rate, _meta = load_audio(source)
        processed, out_rate = self.run(samples, rate)
        destination.parent.mkdir(parents=True, exist_ok=True)
        write_audio(destination, processed, out_rate)
        return {
            "source": str(source),
            "destination": str(destination),
            "backend": backend_status(),
            "history": [record.__dict__ for record in self.history],
        }
