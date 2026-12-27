"""文件体积与运行时内存占用。"""
from __future__ import annotations

import numpy as np

from audioqa.models import SEVERITY_WARNING, FileMetrics, Finding


def detect(metrics: FileMetrics, samples: np.ndarray | None, spec: dict) -> list[Finding]:
    findings: list[Finding] = []
    rules = spec.get("size", {})
    max_file = int(rules.get("max_file_bytes", 15 * 1024 * 1024))
    max_decoded = int(rules.get("max_decoded_bytes", 30 * 1024 * 1024))
    max_duration = float(rules.get("max_duration_s", 180.0))
    if metrics.file_bytes and metrics.file_bytes > max_file:
        findings.append(Finding(
            code="oversized",
            severity=SEVERITY_WARNING,
            message=f"文件体积 {metrics.file_bytes} 字节，超过上限 {max_file}",
            file=metrics.relative_path,
            metrics={"file_bytes": metrics.file_bytes, "max_file_bytes": max_file},
            repairable=True,
            repair="reduce_footprint",
        ))
    if metrics.decoded_bytes and metrics.decoded_bytes > max_decoded:
        findings.append(Finding(
            code="memory_cost",
            severity=SEVERITY_WARNING,
            message=f"解码后约占用 {metrics.decoded_bytes} 字节内存，超过上限 {max_decoded}",
            file=metrics.relative_path,
            metrics={"decoded_bytes": metrics.decoded_bytes, "max_decoded_bytes": max_decoded},
            repairable=True,
            repair="reduce_footprint",
        ))
    if metrics.duration_s and metrics.duration_s > max_duration:
        findings.append(Finding(
            code="oversized",
            severity=SEVERITY_WARNING,
            message=f"时长 {metrics.duration_s:.1f} 秒，超过上限 {max_duration:.1f} 秒",
            file=metrics.relative_path,
            metrics={"duration_s": metrics.duration_s, "max_duration_s": max_duration},
            repairable=False,
        ))
    return findings
