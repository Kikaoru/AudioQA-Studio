"""循环接缝。"""
from __future__ import annotations

import numpy as np

from audioqa.models import SEVERITY_WARNING, FileMetrics, Finding


def detect(metrics: FileMetrics, samples: np.ndarray | None, spec: dict) -> list[Finding]:
    if not metrics.loop_candidate:
        return []
    rules = spec.get("loops", {})
    max_jump = float(rules.get("max_seam_jump", 0.08))
    min_corr = float(rules.get("min_seam_corr", 0.15))
    jump = metrics.loop_seam_jump if metrics.loop_seam_jump is not None else 0.0
    continuity = metrics.loop_seam_corr if metrics.loop_seam_corr is not None else 1.0
    if jump > max_jump or continuity < min_corr:
        return [Finding(
            code="loop_seam",
            severity=SEVERITY_WARNING,
            message=f"循环接缝不自然：跳变 {jump:.3f}，连续性 {continuity:.2f}",
            file=metrics.relative_path,
            metrics={"loop_seam_jump": jump, "loop_seam_corr": continuity},
            repairable=True,
            repair="fix_loop_seam",
        )]
    return []
