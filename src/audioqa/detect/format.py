"""采样率与位深一致性。"""
from __future__ import annotations

import numpy as np

from audioqa.models import SEVERITY_ERROR, FileMetrics, Finding


def detect(metrics: FileMetrics, samples: np.ndarray | None, spec: dict) -> list[Finding]:
    findings: list[Finding] = []
    allowed_rates = spec.get("allowed_sample_rates") or [spec.get("sample_rate")]
    allowed_rates = [int(x) for x in allowed_rates if x]
    target_rate = int(spec.get("sample_rate") or (allowed_rates[0] if allowed_rates else 0))
    if metrics.sample_rate and allowed_rates and metrics.sample_rate not in allowed_rates:
        findings.append(Finding(
            code="sample_rate",
            severity=SEVERITY_ERROR,
            message=f"采样率 {metrics.sample_rate} Hz 不在规格 {allowed_rates} 内",
            file=metrics.relative_path,
            metrics={"sample_rate": metrics.sample_rate, "expected": target_rate},
            repairable=True,
            repair="resample",
        ))
    allowed_depths = spec.get("allowed_bit_depths") or [spec.get("bit_depth")]
    allowed_depths = [int(x) for x in allowed_depths if x]
    target_depth = int(spec.get("bit_depth") or (allowed_depths[0] if allowed_depths else 16))
    if metrics.bit_depth and allowed_depths and metrics.bit_depth not in allowed_depths:
        findings.append(Finding(
            code="bit_depth",
            severity=SEVERITY_ERROR,
            message=f"位深 {metrics.bit_depth} bit 不在规格 {allowed_depths} 内",
            file=metrics.relative_path,
            metrics={"bit_depth": metrics.bit_depth, "expected": target_depth},
            repairable=True,
            repair="convert_bit_depth",
        ))
    return findings
