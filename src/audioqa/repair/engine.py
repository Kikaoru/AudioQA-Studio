"""执行修复计划。始终写入新目录，并在写前核对源文件哈希。"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

import shutil

from audioqa.detect.pipeline import analyze_file
from audioqa.dsp import sha256_file
from audioqa.errors import ScanCancelled
from audioqa.io import assert_not_overwrite, load_audio, write_audio
from audioqa.models import FileResult, RepairAction, RepairResult
from audioqa.repair.ops import apply_operation
from audioqa.repair.planner import plan_file


def repair_file(
    result: FileResult,
    source_root: Path,
    output_root: Path,
    spec: dict,
    actions: list[RepairAction] | None = None,
) -> RepairResult:
    relative = result.metrics.relative_path
    source = Path(result.metrics.path)
    planned = actions if actions is not None else plan_file(result, spec)
    if not planned:
        return RepairResult(
            file=relative,
            source=str(source),
            output=None,
            actions=[],
            written=False,
            skipped_reason="没有可自动修复的问题",
            source_sha256=result.metrics.sha256,
        )
    digest = sha256_file(source)
    if result.metrics.sha256 and digest != result.metrics.sha256:
        raise RuntimeError(f"源文件在检测后发生变化: {relative}")
    samples, rate, _meta = load_audio(source)
    bit_depth = int(spec.get("bit_depth", 16))
    applied: list[RepairAction] = []
    for action in planned:
        try:
            samples, rate = apply_operation(samples, rate, action.operation, action.params)
            applied.append(action)
            if action.operation in {"convert_bit_depth", "reduce_footprint"}:
                bit_depth = int(action.params.get("bit_depth", bit_depth))
        except ValueError:
            continue
    if not applied:
        return RepairResult(
            file=relative,
            source=str(source),
            output=None,
            actions=planned,
            written=False,
            skipped_reason="计划中的修复均未能执行",
            source_sha256=digest,
        )
    suffix = ".wav"
    for action in applied:
        if action.operation == "convert_container":
            fmt = str(action.params.get("format", "wav")).lower()
            suffix = "." + ("aiff" if fmt == "aif" else fmt)
    target = output_root / Path(relative).with_suffix(suffix)
    backup_root = output_root.parent / "backup"
    backup_path = backup_root / relative
    backup_path.parent.mkdir(parents=True, exist_ok=True)
    if not backup_path.exists():
        shutil.copy2(source, backup_path)
    assert_not_overwrite(source, target)
    if sha256_file(source) != digest:
        raise RuntimeError(f"写出前源文件哈希变化: {relative}")
    write_audio(target, samples, rate, bit_depth=bit_depth, fmt=suffix.lstrip("."))
    after_result = analyze_file(target, output_root, spec)
    return RepairResult(
        file=relative,
        source=str(source),
        output=str(target),
        actions=applied,
        written=True,
        source_sha256=digest,
        output_sha256=sha256_file(target),
        before=result.metrics.to_dict(),
        after=after_result.metrics.to_dict(),
    )


def repair_library(
    results: list[FileResult],
    source_root: Path,
    output_root: Path,
    spec: dict,
    *,
    progress: Callable[[int, int, str], None] | None = None,
    cancel: Callable[[], bool] | None = None,
    selected: set[str] | None = None,
) -> list[RepairResult]:
    output_root.mkdir(parents=True, exist_ok=True)
    repaired: list[RepairResult] = []
    total = len(results)
    for index, result in enumerate(results, start=1):
        if cancel and cancel():
            raise ScanCancelled()
        relative = result.metrics.relative_path
        if selected is not None and relative not in selected:
            repaired.append(RepairResult(
                file=relative,
                source=str(result.metrics.path),
                output=None,
                actions=[],
                written=False,
                skipped_reason="未选入本次修复",
                source_sha256=result.metrics.sha256,
            ))
        else:
            try:
                repaired.append(repair_file(result, source_root, output_root, spec))
            except Exception as error:
                repaired.append(RepairResult(
                    file=relative,
                    source=str(result.metrics.path),
                    output=None,
                    actions=[],
                    written=False,
                    skipped_reason=f"修复失败: {error}",
                    source_sha256=result.metrics.sha256,
                ))
        if progress:
            progress(index, total, relative)
    return repaired
