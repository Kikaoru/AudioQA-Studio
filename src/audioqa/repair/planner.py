"""根据检测结果生成修复计划。重复文件只报告，不自动删除。"""
from __future__ import annotations

from audioqa.models import FileResult, Finding, RepairAction
from audioqa.spec import expected_channels

# 处理顺序：声道 → 采样率/位深 → 静音 → 工频/噪声 → 削波 → 响度 → 循环接缝 → 体积
ORDER = [
    "convert_channels",
    "resample",
    "convert_bit_depth",
    "convert_container",
    "remove_dc",
    "trim_silence",
    "fade",
    "notch_hum",
    "reduce_noise",
    "declip",
    "normalize_peak",
    "normalize_loudness",
    "fix_loop_seam",
    "reduce_footprint",
]


def preview_plan(results: list[FileResult], spec: dict, selected: set[str] | None = None) -> list[dict]:
    rows = []
    for result in results:
        relative = result.metrics.relative_path
        if selected is not None and relative not in selected:
            continue
        actions = plan_file(result, spec)
        if not actions:
            continue
        rows.append({
            "file": relative,
            "operations": [action.operation for action in actions],
            "params": [action.params for action in actions],
            "reasons": [action.reason for action in actions],
            "source": result.metrics.path,
        })
    return rows


def plan_file(result: FileResult, spec: dict) -> list[RepairAction]:
    if not result.metrics.readable:
        return []
    chosen: dict[str, RepairAction] = {}
    for finding in result.findings:
        if not finding.repairable or not finding.repair:
            continue
        action = _action_for(result, finding, spec)
        if action is None:
            continue
        chosen[action.operation] = action
    return [chosen[name] for name in ORDER if name in chosen]


def _action_for(result: FileResult, finding: Finding, spec: dict) -> RepairAction | None:
    metrics = result.metrics
    op = finding.repair
    path = metrics.relative_path
    if op == "resample":
        target = int(spec.get("sample_rate", 48000))
        return RepairAction(path, "resample", {"target_rate": target}, finding.message)
    if op == "convert_bit_depth":
        target = int(spec.get("bit_depth", 16))
        return RepairAction(path, "convert_bit_depth", {"bit_depth": target}, finding.message)
    if op == "convert_container":
        return RepairAction(path, "convert_container", {"format": "wav"}, finding.message)
    if op == "convert_channels":
        target = expected_channels(path, spec)
        allowed = [int(x) for x in spec.get("channels", {}).get("allowed", [1, 2])]
        if metrics.channels and metrics.channels not in allowed:
            target = 1 if metrics.channels > 2 else allowed[0]
        return RepairAction(path, "convert_channels", {"channels": target}, finding.message)
    if op == "trim_silence":
        internal = (metrics.longest_internal_silence_s or 0) > float(
            spec.get("silence", {}).get("max_internal_s", 0.35)
        )
        return RepairAction(path, "trim_silence", {"internal": internal}, finding.message)
    if op == "notch_hum":
        hz = (metrics.hum_hz or [50])[0]
        return RepairAction(path, "notch_hum", {"hz": hz}, finding.message)
    if op == "reduce_noise":
        return RepairAction(path, "reduce_noise", {"strength": 0.55}, finding.message)
    if op == "declip":
        return RepairAction(path, "declip", {}, finding.message)
    if op == "remove_dc":
        return RepairAction(path, "remove_dc", {}, finding.message)
    if op == "normalize_peak":
        peak_dbfs = float(spec.get("loudness", {}).get("peak_dbfs", -1.0))
        return RepairAction(path, "normalize_peak", {"target_peak": 10 ** (peak_dbfs / 20.0)}, finding.message)
    if op == "fade":
        return RepairAction(path, "fade", {"fade_in_ms": 8.0, "fade_out_ms": 12.0}, finding.message)
    if op == "normalize_loudness":
        loud = spec.get("loudness", {})
        return RepairAction(
            path,
            "normalize_loudness",
            {
                "target_lufs": float(loud.get("target_lufs", -16.0)),
                "peak_dbfs": float(loud.get("peak_dbfs", -1.0)),
            },
            finding.message,
        )
    if op == "fix_loop_seam":
        ms = float(spec.get("loops", {}).get("crossfade_ms", 30))
        return RepairAction(path, "fix_loop_seam", {"crossfade_ms": ms}, finding.message)
    if op == "reduce_footprint":
        return RepairAction(
            path,
            "reduce_footprint",
            {
                "target_rate": int(spec.get("sample_rate", 48000)),
                "bit_depth": int(spec.get("bit_depth", 16)),
            },
            finding.message,
        )
    return None
