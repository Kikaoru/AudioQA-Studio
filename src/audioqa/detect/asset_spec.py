"""项目音频资产规格：格式、命名与其它硬性约束。"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from audioqa.models import SEVERITY_ERROR, SEVERITY_WARNING, FileMetrics, Finding


def detect(metrics: FileMetrics, samples: np.ndarray | None, spec: dict) -> list[Finding]:
    findings: list[Finding] = []
    allowed_formats = [str(x).lower() for x in spec.get("allowed_formats", ["wav"])]
    fmt = (metrics.format or Path(metrics.relative_path).suffix.lstrip(".")).lower()
    suffix = Path(metrics.relative_path).suffix.lstrip(".").lower()
    if suffix == "aif":
        suffix = "aiff"
    check = suffix or fmt
    if allowed_formats and check not in allowed_formats and fmt not in allowed_formats:
        findings.append(Finding(
            code="spec_violation",
            severity=SEVERITY_ERROR,
            message=f"格式 {check or fmt} 不在项目允许列表 {allowed_formats}",
            file=metrics.relative_path,
            metrics={"format": fmt, "suffix": suffix, "allowed_formats": allowed_formats},
            repairable=True,
            repair="convert_container",
        ))
    naming = spec.get("naming", {})
    pattern = naming.get("pattern")
    if pattern:
        name = Path(metrics.relative_path).name
        if not re.match(pattern, name):
            severity = SEVERITY_ERROR if naming.get("required") else SEVERITY_WARNING
            findings.append(Finding(
                code="spec_violation",
                severity=severity,
                message=f"文件名 {name} 不符合命名规格",
                file=metrics.relative_path,
                metrics={"name": name, "pattern": pattern},
                repairable=False,
                metric="filename",
                measured=name,
                threshold=pattern,
                suggested_repair=None,
            ))
    return findings
