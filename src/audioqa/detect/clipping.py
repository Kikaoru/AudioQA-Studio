"""削波与失真。"""
from __future__ import annotations

import numpy as np

from audioqa.models import SEVERITY_ERROR, SEVERITY_WARNING, FileMetrics, Finding


def detect(metrics: FileMetrics, samples: np.ndarray | None, spec: dict) -> list[Finding]:
    findings: list[Finding] = []
    rules = spec.get("clipping", {})
    clip_limit = float(rules.get("fraction", 0.002))
    flat_limit = float(rules.get("flat_top_fraction", 0.001))
    clipped = metrics.clipped_fraction or 0.0
    flat = metrics.flat_top_fraction or 0.0
    if clipped >= clip_limit:
        findings.append(Finding(
            code="clipping",
            severity=SEVERITY_ERROR,
            message=f"削波样本占比 {clipped:.4%}，超过阈值 {clip_limit:.4%}",
            file=metrics.relative_path,
            metrics={"clipped_fraction": clipped, "peak": metrics.peak},
            repairable=True,
            repair="declip",
        ))
    if flat >= flat_limit and clipped < clip_limit:
        findings.append(Finding(
            code="distortion",
            severity=SEVERITY_WARNING,
            message=f"检测到满幅平台，平台占比 {flat:.4%}，可能存在硬失真",
            file=metrics.relative_path,
            metrics={"flat_top_fraction": flat, "peak": metrics.peak},
            repairable=True,
            repair="declip",
        ))
    elif flat >= flat_limit and clipped >= clip_limit:
        findings.append(Finding(
            code="distortion",
            severity=SEVERITY_WARNING,
            message=f"削波伴随满幅平台，平台占比 {flat:.4%}",
            file=metrics.relative_path,
            metrics={"flat_top_fraction": flat, "clipped_fraction": clipped},
            repairable=True,
            repair="declip",
        ))
    peak_limit = float(spec.get("loudness", {}).get("peak_dbfs", -1.0))
    if metrics.peak is not None and metrics.peak > 10 ** (peak_limit / 20.0) + 1e-6:
        if clipped < clip_limit:
            findings.append(Finding(
                code="distortion",
                severity=SEVERITY_WARNING,
                message=f"峰值 {metrics.peak:.3f} 超过规格峰值上限 {peak_limit} dBFS",
                file=metrics.relative_path,
                metrics={"peak": metrics.peak, "peak_dbfs_limit": peak_limit},
                repairable=True,
                repair="normalize_loudness",
            ))
    return findings
