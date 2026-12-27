"""背景噪声与工频干扰。"""
from __future__ import annotations

import numpy as np

from audioqa.models import SEVERITY_WARNING, FileMetrics, Finding


def detect(metrics: FileMetrics, samples: np.ndarray | None, spec: dict) -> list[Finding]:
    findings: list[Finding] = []
    rules = spec.get("noise", {})
    max_floor = float(rules.get("max_noise_floor_dbfs", -48.0))
    min_snr = float(rules.get("min_snr_db", 18.0))
    floor = metrics.noise_floor_dbfs
    snr = metrics.snr_db
    flatness = metrics.spectral_flatness or 0.0
    spec_floor = metrics.spectral_floor_db
    max_spec_floor = float(rules.get("max_spectral_floor_db", -80.0))
    silent = (metrics.silent_frame_fraction or 0.0) >= float(
        spec.get("silence", {}).get("fully_silent_fraction", 0.95)
    )
    if not silent and floor is not None and snr is not None:
        # 稳态乐音的帧能量接近，不能把信号本身当成噪声底。
        noisy_tail = floor > max_floor and snr >= 8.0
        noise_like = floor > max_floor and flatness >= 0.25 and snr < min_snr
        hiss = spec_floor is not None and spec_floor > max_spec_floor and flatness >= 0.04
        if noisy_tail or noise_like or hiss:
            findings.append(Finding(
                code="background_noise",
                severity=SEVERITY_WARNING,
                message=f"噪声底 {floor:.1f} dBFS，估计信噪比 {snr:.1f} dB",
                file=metrics.relative_path,
                metrics={
                    "noise_floor_dbfs": floor,
                    "snr_db": snr,
                    "spectral_flatness": flatness,
                    "spectral_floor_db": spec_floor,
                },
                repairable=True,
                repair="reduce_noise",
            ))
    if rules.get("hum", True) and metrics.hum_hz:
        findings.append(Finding(
            code="hum",
            severity=SEVERITY_WARNING,
            message=f"检测到工频候选 {metrics.hum_hz} Hz",
            file=metrics.relative_path,
            metrics={"hum_hz": metrics.hum_hz, "hum_ratios": metrics.hum_ratios},
            repairable=True,
            repair="notch_hum",
        ))
    return findings
