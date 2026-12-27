"""检测器协议。后续引擎集成可复用同一套 Finding 输出。"""
from __future__ import annotations

from typing import Protocol

import numpy as np

from audioqa.models import FileMetrics, Finding


class Detector(Protocol):
    code: str

    def detect(
        self,
        metrics: FileMetrics,
        samples: np.ndarray | None,
        spec: dict,
    ) -> list[Finding]:
        ...
