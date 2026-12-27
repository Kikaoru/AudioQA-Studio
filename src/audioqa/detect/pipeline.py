"""按文件执行检测器，再汇总库级问题。"""
from __future__ import annotations

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable

import numpy as np

from audioqa.detect import asset_spec, channels, clipping, duplicates, format as format_detect
from audioqa.detect import loop, loudness, noise, silence, size
from audioqa.detect.measure import measure_file
from audioqa.errors import ScanCancelled
from audioqa.io import discover_audio
from audioqa.models import SEVERITY_ERROR, SEVERITY_WARNING, FileMetrics, FileResult, Finding
from audioqa.spec import load_spec

FILE_DETECTORS = (
    format_detect.detect,
    clipping.detect,
    noise.detect,
    loudness.detect,
    loop.detect,
    channels.detect,
    size.detect,
    silence.detect,
    asset_spec.detect,
)


def analyze_file(path: Path, root: Path, spec: dict) -> FileResult:
    metrics, samples = measure_file(path, root, spec)
    findings: list[Finding] = []
    if not metrics.readable:
        findings.append(Finding(
            code="unreadable",
            severity=SEVERITY_ERROR,
            message=f"无法读取音频：{metrics.error}",
            file=metrics.relative_path,
            metrics={"error": metrics.error},
            repairable=False,
        ))
        return FileResult(metrics=metrics, findings=findings)
    for detector in FILE_DETECTORS:
        findings.extend(detector(metrics, samples, spec))
    return FileResult(metrics=metrics, findings=findings)


def _library_findings(results: list[FileResult], spec: dict) -> list[Finding]:
    library_dups, file_dups = duplicates.detect_library(results)
    findings = list(library_dups)
    by_path = {item.metrics.relative_path: item for item in results}
    for finding in file_dups:
        target = by_path.get(finding.file or "")
        if target is not None:
            target.findings.append(finding)
    readable = [item for item in results if item.metrics.readable]
    rates = {item.metrics.sample_rate for item in readable if item.metrics.sample_rate}
    depths = {item.metrics.bit_depth for item in readable if item.metrics.bit_depth}
    if len(rates) > 1:
        findings.append(Finding(
            code="sample_rate",
            severity=SEVERITY_WARNING,
            message=f"库内采样率不一致：{sorted(rates)}",
            file=None,
            metrics={"sample_rates": sorted(rates)},
            repairable=True,
            repair="resample",
        ))
    if len(depths) > 1:
        findings.append(Finding(
            code="bit_depth",
            severity=SEVERITY_WARNING,
            message=f"库内位深不一致：{sorted(depths)}",
            file=None,
            metrics={"bit_depths": sorted(depths)},
            repairable=True,
            repair="convert_bit_depth",
        ))

    by_category: dict[str, list[FileResult]] = defaultdict(list)
    for item in readable:
        silent = (item.metrics.silent_frame_fraction or 0) >= 0.95
        if silent or item.metrics.loudness_lufs is None:
            continue
        by_category[item.metrics.category or "default"].append(item)
    spread_limit = float(spec.get("loudness", {}).get("library_spread_lu", 8.0))
    for category, items in by_category.items():
        values = [item.metrics.loudness_lufs for item in items if item.metrics.loudness_lufs is not None]
        if len(values) < 2:
            continue
        spread = float(max(values) - min(values))
        if spread > spread_limit:
            findings.append(Finding(
                code="loudness_inconsistent",
                severity=SEVERITY_WARNING,
                message=f"分类 {category} 的响度跨度 {spread:.1f} LU，超过 {spread_limit:.1f} LU",
                file=None,
                metrics={"category": category, "spread_lu": spread, "count": len(values)},
                repairable=True,
                repair="normalize_loudness",
            ))
            median = float(np.median(values))
            for item in items:
                loud = item.metrics.loudness_lufs
                if loud is None:
                    continue
                if abs(loud - median) > spread_limit / 2:
                    item.findings.append(Finding(
                        code="loudness_inconsistent",
                        severity=SEVERITY_WARNING,
                        message=f"相对分类 {category} 中位响度偏离 {loud - median:+.1f} LU",
                        file=item.metrics.relative_path,
                        metrics={"loudness_lufs": loud, "category_median_lufs": median},
                        repairable=True,
                        repair="normalize_loudness",
                    ))
    return findings


def analyze_library(
    root: Path,
    spec: dict | None = None,
    *,
    workers: int = 4,
    progress: Callable[[int, int, str], None] | None = None,
    cancel: Callable[[], bool] | None = None,
) -> tuple[list[FileResult], list[Finding]]:
    spec = spec or load_spec()
    root = root.resolve()
    files = discover_audio(root)
    results: list[FileResult] = []
    total = len(files)
    workers = max(1, workers)

    def _cancelled() -> bool:
        return bool(cancel and cancel())

    def _run(path: Path) -> FileResult:
        if _cancelled():
            raise ScanCancelled()
        return analyze_file(path, root if root.is_dir() else path.parent, spec)

    if workers == 1 or total <= 1:
        for index, path in enumerate(files, start=1):
            if _cancelled():
                raise ScanCancelled()
            result = _run(path)
            results.append(result)
            if progress:
                progress(index, total, result.metrics.relative_path)
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            future_map = {pool.submit(_run, path): path for path in files}
            done = 0
            unordered: dict[str, FileResult] = {}
            try:
                for future in as_completed(future_map):
                    if _cancelled():
                        for pending in future_map:
                            pending.cancel()
                        raise ScanCancelled()
                    result = future.result()
                    unordered[result.metrics.relative_path] = result
                    done += 1
                    if progress:
                        progress(done, total, result.metrics.relative_path)
            except ScanCancelled:
                for pending in future_map:
                    pending.cancel()
                raise
            results = [unordered[key] for key in sorted(unordered)]

    library = _library_findings(results, spec)
    return results, library
