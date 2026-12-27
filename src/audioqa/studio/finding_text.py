"""Localized finding text for the studio interface."""
from __future__ import annotations

from audioqa.models import Finding
from audioqa.studio.i18n import TR


def finding_message(finding: Finding) -> str:
    if TR.language != "en":
        return finding.message
    metrics = finding.metrics or {}
    code = finding.code
    if code == "unreadable":
        return f"Unable to read audio: {metrics.get('error') or finding.message}"
    if code == "sample_rate" and finding.file is None:
        return f"Library sample rates are inconsistent: {metrics.get('sample_rates')}"
    if code == "sample_rate":
        return f"Sample rate {metrics.get('sample_rate')} Hz is outside {metrics.get('expected')} Hz specification"
    if code == "bit_depth" and finding.file is None:
        return f"Library bit depths are inconsistent: {metrics.get('bit_depths')}"
    if code == "bit_depth":
        return f"Bit depth {metrics.get('bit_depth')} bit is outside the specification"
    if code == "clipping":
        fraction = metrics.get("clipped_fraction")
        return f"Clipped sample fraction {fraction:.4%}" if isinstance(fraction, float) else finding.message
    if code == "distortion":
        if "flat_top_fraction" in metrics and "clipped_fraction" in metrics:
            return f"Clipping with flat-top plateau, fraction {metrics['flat_top_fraction']:.4%}"
        if "flat_top_fraction" in metrics:
            return f"Flat-top plateau detected, fraction {metrics['flat_top_fraction']:.4%}"
        if "peak" in metrics:
            return f"Peak {metrics['peak']:.3f} exceeds the peak ceiling"
        return "Possible hard distortion"
    if code == "background_noise":
        floor = metrics.get("noise_floor_dbfs")
        snr = metrics.get("snr_db")
        if floor is not None and snr is not None:
            return f"Noise floor {floor:.1f} dBFS, estimated SNR {snr:.1f} dB"
    if code == "hum":
        return f"Mains hum candidates: {metrics.get('hum_hz')} Hz"
    if code == "loudness":
        loud = metrics.get("loudness_lufs")
        target = metrics.get("target_lufs")
        delta = metrics.get("delta_lu")
        if loud is not None and target is not None and delta is not None:
            return f"Loudness {loud:.1f} LUFS, {delta:+.1f} LU from target {target:.1f} LUFS"
    if code == "loudness_inconsistent" and finding.file is None:
        spread = metrics.get("spread_lu")
        category = metrics.get("category")
        if spread is not None:
            return f"Category {category} loudness spread {spread:.1f} LU exceeds the limit"
    if code == "loudness_inconsistent":
        loud = metrics.get("loudness_lufs")
        median = metrics.get("category_median_lufs")
        if loud is not None and median is not None:
            return f"Loudness {loud:.1f} LUFS is {loud - median:+.1f} LU from the category median"
    if code == "loop_seam":
        jump = metrics.get("loop_seam_jump")
        corr = metrics.get("loop_seam_corr")
        if jump is not None and corr is not None:
            return f"Unnatural loop seam: jump {jump:.3f}, continuity {corr:.2f}"
    if code == "duplicate":
        group = metrics.get("group") or []
        kind = metrics.get("kind")
        if finding.file is None:
            label = "identical bytes" if kind == "bytes" else "identical decoded content"
            return f"{len(group)} files have {label}: {', '.join(group)}"
        others = max(len(group) - 1, 0)
        label = "identical bytes" if kind == "bytes" else "identical decoded content"
        return f"Shares {label} with {others} other file(s)"
    if code == "channels":
        if "allowed" in metrics:
            return f"Channel count {metrics.get('channels')} is outside {metrics.get('allowed')}"
        if "dual_mono_diff" in metrics:
            return "Left and right channels are nearly identical; mono is more appropriate"
        if "channel_rms" in metrics:
            return "One channel is nearly silent; the layout may be wrong"
        return f"Channel count {metrics.get('channels')} does not match expected {metrics.get('expected')}"
    if code == "silence":
        if "silent_frame_fraction" in metrics:
            return f"Almost entirely silent, silent-frame fraction {metrics['silent_frame_fraction']:.1%}"
        parts = []
        if metrics.get("leading_silence_s") is not None:
            parts.append(f"leading {metrics['leading_silence_s']:.2f}s")
        if metrics.get("trailing_silence_s") is not None:
            parts.append(f"trailing {metrics['trailing_silence_s']:.2f}s")
        if metrics.get("longest_internal_silence_s"):
            parts.append(f"internal {metrics['longest_internal_silence_s']:.2f}s")
        return "Excess silence: " + ", ".join(parts) if parts else "Excess silence"
    if code == "oversized" and "duration_s" in metrics:
        return f"Duration {metrics['duration_s']:.1f}s exceeds {metrics.get('max_duration_s')}s"
    if code == "oversized":
        return f"File size {metrics.get('file_bytes')} bytes exceeds {metrics.get('max_file_bytes')}"
    if code == "memory_cost":
        return f"Decoded size {metrics.get('decoded_bytes')} bytes exceeds {metrics.get('max_decoded_bytes')}"
    if code == "spec_violation":
        if "pattern" in metrics:
            return f"File name {metrics.get('name')} does not match the naming specification"
        return f"Format {metrics.get('suffix') or metrics.get('format')} is not in {metrics.get('allowed_formats')}"
    return finding.message
