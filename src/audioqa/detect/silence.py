"""无效静音。"""
from __future__ import annotations

import numpy as np

from audioqa.models import SEVERITY_ERROR, SEVERITY_WARNING, FileMetrics, Finding


def detect(metrics: FileMetrics, samples: np.ndarray | None, spec: dict) -> list[Finding]:
    findings: list[Finding] = []
    rules = spec.get("silence", {})
    fully = float(rules.get("fully_silent_fraction", 0.95))
    silent_fraction = metrics.silent_frame_fraction or 0.0
    if silent_fraction >= fully:
        findings.append(Finding(
            code="silence",
            severity=SEVERITY_ERROR,
            message=f"几乎整段静音，静音帧占比 {silent_fraction:.1%}",
            file=metrics.relative_path,
            metrics={"silent_frame_fraction": silent_fraction},
            repairable=False,
        ))
        return findings
    lead = metrics.leading_silence_s or 0.0
    trail = metrics.trailing_silence_s or 0.0
    internal = metrics.longest_internal_silence_s or 0.0
    max_lead = float(rules.get("max_leading_s", 0.08))
    max_trail = float(rules.get("max_trailing_s", 0.12))
    max_internal = float(rules.get("max_internal_s", 0.35))
    problems = []
    if lead > max_lead:
        problems.append(f"前导静音 {lead:.2f}s")
    if trail > max_trail:
        problems.append(f"尾部静音 {trail:.2f}s")
    if internal > max_internal:
        problems.append(f"内部静音 {internal:.2f}s")
    if problems:
        findings.append(Finding(
            code="silence",
            severity=SEVERITY_WARNING,
            message="存在过长无效静音：" + "，".join(problems),
            file=metrics.relative_path,
            metrics={
                "leading_silence_s": lead,
                "trailing_silence_s": trail,
                "longest_internal_silence_s": internal,
            },
            repairable=True,
            repair="trim_silence",
        ))
    return findings
