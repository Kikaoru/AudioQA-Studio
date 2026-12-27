"""Build measured PASS/INFO/WARNING/ERROR check rows. PASS requires a real measurement."""
from __future__ import annotations

from audioqa.models import (
    SEVERITY_ERROR,
    SEVERITY_INFO,
    SEVERITY_PASS,
    SEVERITY_WARNING,
    FileMetrics,
    Finding,
)


def _check(
    *,
    code: str,
    metric: str,
    measured,
    threshold,
    severity: str,
    message: str,
    file: str | None,
    location: str | None = None,
    repair: str | None = None,
    extra: dict | None = None,
) -> Finding:
    if measured is None and severity == SEVERITY_PASS:
        severity = SEVERITY_INFO
        message = f"{metric} was not measured"
    return Finding(
        code=code,
        severity=severity,
        message=message,
        file=file,
        metrics=extra or {},
        repairable=bool(repair) and severity in {SEVERITY_WARNING, SEVERITY_ERROR},
        repair=repair if severity in {SEVERITY_WARNING, SEVERITY_ERROR} else None,
        metric=metric,
        measured=measured,
        threshold=threshold,
        location=location,
        suggested_repair=repair,
    )


def build_checks(metrics: FileMetrics, spec: dict, findings: list[Finding]) -> list[Finding]:
    path = metrics.relative_path
    issue_codes = {item.code for item in findings}
    checks: list[Finding] = []
    if not metrics.readable:
        checks.append(_check(
            code="corrupted" if not metrics.unsupported else "unsupported",
            metric="readable",
            measured=False,
            threshold=True,
            severity=SEVERITY_ERROR,
            message=metrics.error or "File could not be decoded",
            file=path,
        ))
        return checks

    clip_limit = float(spec.get("clipping", {}).get("fraction", 0.002))
    clipped = metrics.clipped_fraction
    checks.append(_check(
        code="clipping",
        metric="clipped_fraction",
        measured=clipped,
        threshold=clip_limit,
        severity=SEVERITY_ERROR if "clipping" in issue_codes else SEVERITY_PASS,
        message=f"Clipped fraction {clipped}",
        file=path,
        repair="declip",
        extra={"clipped_fraction": clipped, "peak": metrics.peak},
    ))

    dc_limit = float(spec.get("dc_offset", {}).get("max_abs", 0.002))
    dc_value = metrics.dc_offset
    dc_bad = dc_value is not None and dc_value > dc_limit
    checks.append(_check(
        code="dc_offset",
        metric="dc_offset",
        measured=dc_value,
        threshold=dc_limit,
        severity=SEVERITY_WARNING if dc_bad else SEVERITY_PASS,
        message=f"DC offset {dc_value}",
        file=path,
        repair="remove_dc",
        extra={"dc_offset": dc_value, "dc_offset_dbfs": metrics.dc_offset_dbfs},
    ))

    silent = metrics.silent_frame_fraction
    fully = float(spec.get("silence", {}).get("fully_silent_fraction", 0.95))
    checks.append(_check(
        code="silence",
        metric="silent_frame_fraction",
        measured=silent,
        threshold=fully,
        severity=SEVERITY_ERROR if silent is not None and silent >= fully else (
            SEVERITY_WARNING if "silence" in issue_codes else SEVERITY_PASS
        ),
        message=f"Silent frame fraction {silent}",
        file=path,
        location=_silence_location(metrics),
        repair="trim_silence",
        extra={
            "leading_silence_s": metrics.leading_silence_s,
            "trailing_silence_s": metrics.trailing_silence_s,
            "longest_internal_silence_s": metrics.longest_internal_silence_s,
        },
    ))

    floor_limit = float(spec.get("noise", {}).get("max_noise_floor_dbfs", -48.0))
    checks.append(_check(
        code="noise_floor",
        metric="noise_floor_dbfs",
        measured=metrics.noise_floor_dbfs,
        threshold=floor_limit,
        severity=SEVERITY_WARNING if "background_noise" in issue_codes else SEVERITY_PASS,
        message=f"Noise floor {metrics.noise_floor_dbfs} dBFS",
        file=path,
        repair="reduce_noise",
    ))

    peak_limit = float(spec.get("loudness", {}).get("peak_dbfs", -1.0))
    peak_lin = 10 ** (peak_limit / 20.0)
    peak_bad = metrics.peak is not None and metrics.peak > peak_lin + 1e-6
    checks.append(_check(
        code="peak",
        metric="peak",
        measured=metrics.peak,
        threshold=peak_lin,
        severity=SEVERITY_WARNING if peak_bad else SEVERITY_PASS,
        message=f"Peak {metrics.peak}",
        file=path,
        repair="normalize_peak",
    ))

    checks.append(_check(
        code="rms",
        metric="rms_dbfs",
        measured=metrics.rms_dbfs,
        threshold=None,
        severity=SEVERITY_INFO if metrics.rms_dbfs is not None else SEVERITY_INFO,
        message=f"RMS {metrics.rms_dbfs} dBFS",
        file=path,
    ))

    target = float(spec.get("loudness", {}).get("target_lufs", -16.0))
    tolerance = float(spec.get("loudness", {}).get("tolerance_lu", 4.0))
    checks.append(_check(
        code="loudness",
        metric="loudness_lufs",
        measured=metrics.loudness_lufs,
        threshold={"target_lufs": target, "tolerance_lu": tolerance},
        severity=SEVERITY_WARNING if "loudness" in issue_codes else SEVERITY_PASS,
        message=f"Loudness {metrics.loudness_lufs} LUFS",
        file=path,
        repair="normalize_loudness",
    ))

    tp_limit = float(spec.get("true_peak", {}).get("max_dbtp", peak_limit))
    tp_bad = metrics.true_peak_dbtp is not None and metrics.true_peak_dbtp > tp_limit + 0.05
    checks.append(_check(
        code="true_peak",
        metric="true_peak_dbtp",
        measured=metrics.true_peak_dbtp,
        threshold=tp_limit,
        severity=SEVERITY_WARNING if tp_bad else SEVERITY_PASS,
        message=f"True peak {metrics.true_peak_dbtp} dBTP",
        file=path,
        repair="normalize_peak",
        extra={"true_peak": metrics.true_peak},
    ))

    allowed_rates = spec.get("allowed_sample_rates") or [spec.get("sample_rate")]
    checks.append(_check(
        code="sample_rate",
        metric="sample_rate",
        measured=metrics.sample_rate,
        threshold=allowed_rates,
        severity=SEVERITY_ERROR if "sample_rate" in issue_codes else SEVERITY_PASS,
        message=f"Sample rate {metrics.sample_rate}",
        file=path,
        repair="resample",
    ))

    allowed_depths = spec.get("allowed_bit_depths") or [spec.get("bit_depth")]
    checks.append(_check(
        code="bit_depth",
        metric="bit_depth",
        measured=metrics.bit_depth,
        threshold=allowed_depths,
        severity=SEVERITY_ERROR if "bit_depth" in issue_codes else SEVERITY_PASS,
        message=f"Bit depth {metrics.bit_depth}",
        file=path,
        repair="convert_bit_depth",
    ))

    checks.append(_check(
        code="channels",
        metric="channels",
        measured=metrics.channels,
        threshold=spec.get("channels", {}).get("allowed", [1, 2]),
        severity=SEVERITY_ERROR if "channels" in issue_codes and any(
            item.code == "channels" and item.severity == SEVERITY_ERROR for item in findings
        ) else (SEVERITY_WARNING if "channels" in issue_codes else SEVERITY_PASS),
        message=f"Channels {metrics.channels}",
        file=path,
        repair="convert_channels",
    ))

    hum_limit = float(spec.get("noise", {}).get("hum_band_fraction", 0.12))
    hum_measured = max((metrics.hum_ratios or {}).values(), default=0.0)
    checks.append(_check(
        code="hum",
        metric="hum_ratio",
        measured=hum_measured,
        threshold=hum_limit,
        severity=SEVERITY_WARNING if "hum" in issue_codes else SEVERITY_PASS,
        message=f"Hum ratios {metrics.hum_ratios}",
        file=path,
        repair="notch_hum",
        extra={"hum_hz": metrics.hum_hz, "hum_ratios": metrics.hum_ratios},
    ))

    checks.append(_check(
        code="duplicate",
        metric="sha256",
        measured=metrics.sha256,
        threshold="unique",
        severity=SEVERITY_WARNING if "duplicate" in issue_codes else SEVERITY_PASS,
        message="Duplicate hash" if "duplicate" in issue_codes else "Hash measured",
        file=path,
    ))

    if metrics.loop_candidate:
        jump_limit = float(spec.get("loops", {}).get("max_seam_jump", 0.08))
        checks.append(_check(
            code="loop_seam",
            metric="loop_seam_jump",
            measured=metrics.loop_seam_jump,
            threshold=jump_limit,
            severity=SEVERITY_WARNING if "loop_seam" in issue_codes else SEVERITY_PASS,
            message=f"Loop seam jump {metrics.loop_seam_jump}",
            file=path,
            location="end-to-start",
            repair="fix_loop_seam",
            extra={"loop_seam_corr": metrics.loop_seam_corr},
        ))
    else:
        checks.append(_check(
            code="loop_seam",
            metric="loop_seam_jump",
            measured=metrics.loop_seam_jump,
            threshold=None,
            severity=SEVERITY_INFO,
            message="Loop seam measured; file is not classified as a loop candidate",
            file=path,
            location="end-to-start",
        ))

    phase_min = float(spec.get("phase", {}).get("min_correlation", -0.2))
    if metrics.channels and metrics.channels >= 2:
        phase_bad = metrics.phase_correlation is not None and metrics.phase_correlation < phase_min
        checks.append(_check(
            code="phase",
            metric="phase_correlation",
            measured=metrics.phase_correlation,
            threshold=phase_min,
            severity=SEVERITY_WARNING if phase_bad else SEVERITY_PASS,
            message=f"Phase correlation {metrics.phase_correlation}",
            file=path,
        ))
    else:
        checks.append(_check(
            code="phase",
            metric="phase_correlation",
            measured=metrics.phase_correlation,
            threshold=phase_min,
            severity=SEVERITY_INFO,
            message="Phase correlation applies to stereo or multi-channel files",
            file=path,
        ))

    max_decoded = int(spec.get("size", {}).get("max_decoded_bytes", 30 * 1024 * 1024))
    decoded_bad = metrics.decoded_bytes is not None and metrics.decoded_bytes > max_decoded
    checks.append(_check(
        code="memory_cost",
        metric="decoded_bytes",
        measured=metrics.decoded_bytes,
        threshold=max_decoded,
        severity=SEVERITY_WARNING if decoded_bad or "memory_cost" in issue_codes else SEVERITY_PASS,
        message=f"Decoded memory estimate {metrics.decoded_bytes} bytes",
        file=path,
        repair="reduce_footprint",
    ))

    checks.append(_check(
        code="naming",
        metric="filename",
        measured=path.split("/")[-1],
        threshold=spec.get("naming", {}).get("pattern"),
        severity=SEVERITY_WARNING if "spec_violation" in issue_codes and any(
            "命名" in item.message or "name" in (item.metrics or {}) for item in findings
        ) else SEVERITY_PASS,
        message="Filename checked against naming rules",
        file=path,
    ))
    return checks


def extra_issue_findings(metrics: FileMetrics, spec: dict) -> list[Finding]:
    findings: list[Finding] = []
    if not metrics.readable:
        return findings
    dc_limit = float(spec.get("dc_offset", {}).get("max_abs", 0.002))
    if metrics.dc_offset is not None and metrics.dc_offset > dc_limit:
        findings.append(Finding(
            code="dc_offset",
            severity=SEVERITY_WARNING,
            message=f"直流偏移 {metrics.dc_offset:.5f}，超过阈值 {dc_limit:.5f}",
            file=metrics.relative_path,
            metrics={"dc_offset": metrics.dc_offset, "dc_offset_dbfs": metrics.dc_offset_dbfs},
            repairable=True,
            repair="remove_dc",
            metric="dc_offset",
            measured=metrics.dc_offset,
            threshold=dc_limit,
            suggested_repair="remove_dc",
        ))
    peak_limit = float(spec.get("loudness", {}).get("peak_dbfs", -1.0))
    tp_limit = float(spec.get("true_peak", {}).get("max_dbtp", peak_limit))
    if metrics.true_peak_dbtp is not None and metrics.true_peak_dbtp > tp_limit + 0.05:
        findings.append(Finding(
            code="true_peak",
            severity=SEVERITY_WARNING,
            message=f"真峰值 {metrics.true_peak_dbtp:.2f} dBTP，超过阈值 {tp_limit:.2f} dBTP",
            file=metrics.relative_path,
            metrics={"true_peak": metrics.true_peak, "true_peak_dbtp": metrics.true_peak_dbtp},
            repairable=True,
            repair="normalize_peak",
            metric="true_peak_dbtp",
            measured=metrics.true_peak_dbtp,
            threshold=tp_limit,
            suggested_repair="normalize_peak",
        ))
    phase_min = float(spec.get("phase", {}).get("min_correlation", -0.2))
    if (
        metrics.channels
        and metrics.channels >= 2
        and metrics.phase_correlation is not None
        and metrics.phase_correlation < phase_min
    ):
        findings.append(Finding(
            code="phase",
            severity=SEVERITY_WARNING,
            message=f"相位相关 {metrics.phase_correlation:.2f}，低于阈值 {phase_min:.2f}",
            file=metrics.relative_path,
            metrics={"phase_correlation": metrics.phase_correlation},
            repairable=False,
            metric="phase_correlation",
            measured=metrics.phase_correlation,
            threshold=phase_min,
        ))
    return findings


def _silence_location(metrics: FileMetrics) -> str | None:
    parts = []
    if (metrics.leading_silence_s or 0) > 0:
        parts.append(f"head:{metrics.leading_silence_s:.3f}s")
    if (metrics.trailing_silence_s or 0) > 0:
        parts.append(f"tail:{metrics.trailing_silence_s:.3f}s")
    return ",".join(parts) if parts else None
