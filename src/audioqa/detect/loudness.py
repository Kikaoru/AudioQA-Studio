"""响度一致性。库级离散度在 pipeline 中汇总。"""
from __future__ import annotations

import numpy as np

from audioqa.models import SEVERITY_WARNING, FileMetrics, Finding


def detect(metrics: FileMetrics, samples: np.ndarray | None, spec: dict) -> list[Finding]:
    findings: list[Finding] = []
    silent = (metrics.silent_frame_fraction or 0.0) >= float(
        spec.get("silence", {}).get("fully_silent_fraction", 0.95)
    )
    if silent or metrics.loudness_lufs is None:
        return findings
    rules = spec.get("loudness", {})
    target = float(rules.get("target_lufs", -16.0))
    tolerance = float(rules.get("tolerance_lu", 4.0))
    delta = metrics.loudness_lufs - target
    if abs(delta) > tolerance:
        findings.append(Finding(
            code="loudness",
            severity=SEVERITY_WARNING,
            message=f"响度 {metrics.loudness_lufs:.1f} LUFS，偏离目标 {target:.1f} LUFS 共 {delta:+.1f} LU",
            file=metrics.relative_path,
            metrics={
                "loudness_lufs": metrics.loudness_lufs,
                "target_lufs": target,
                "delta_lu": delta,
            },
            repairable=True,
            repair="normalize_loudness",
        ))
    return findings
