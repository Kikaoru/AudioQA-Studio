"""声道布局。"""
from __future__ import annotations

import numpy as np

from audioqa.models import SEVERITY_ERROR, SEVERITY_WARNING, FileMetrics, Finding
from audioqa.spec import expected_channels


def detect(metrics: FileMetrics, samples: np.ndarray | None, spec: dict) -> list[Finding]:
    findings: list[Finding] = []
    if metrics.channels is None:
        return findings
    allowed = [int(x) for x in spec.get("channels", {}).get("allowed", [1, 2])]
    expected = expected_channels(metrics.relative_path, spec)
    if metrics.channels not in allowed:
        findings.append(Finding(
            code="channels",
            severity=SEVERITY_ERROR,
            message=f"声道数 {metrics.channels} 不在允许范围 {allowed}",
            file=metrics.relative_path,
            metrics={"channels": metrics.channels, "expected": expected, "allowed": allowed},
            repairable=metrics.channels > 0,
            repair="convert_channels",
        ))
    elif metrics.channels != expected:
        findings.append(Finding(
            code="channels",
            severity=SEVERITY_ERROR,
            message=f"声道数 {metrics.channels} 与分类期望 {expected} 不符",
            file=metrics.relative_path,
            metrics={"channels": metrics.channels, "expected": expected, "category": metrics.category},
            repairable=True,
            repair="convert_channels",
        ))
    rms = metrics.channel_rms or []
    if len(rms) >= 2:
        if min(rms) < 1e-5 and max(rms) > 1e-3:
            findings.append(Finding(
                code="channels",
                severity=SEVERITY_WARNING,
                message="存在接近静音的声道，布局可能错误",
                file=metrics.relative_path,
                metrics={"channel_rms": rms},
                repairable=True,
                repair="convert_channels",
            ))
        treat_dual = spec.get("channels", {}).get("treat_dual_mono_as_wrong", True)
        if (
            treat_dual
            and expected == 1
            and metrics.channels == 2
            and samples is not None
            and samples.shape[1] == 2
        ):
            diff = float(np.max(np.abs(samples[:, 0] - samples[:, 1])))
            if diff < 1e-4:
                findings.append(Finding(
                    code="channels",
                    severity=SEVERITY_WARNING,
                    message="立体声左右声道几乎相同，更适合作为单声道资产",
                    file=metrics.relative_path,
                    metrics={"dual_mono_diff": diff, "expected": 1},
                    repairable=True,
                    repair="convert_channels",
                ))
    return findings
