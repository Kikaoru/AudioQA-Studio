"""扫描与修复作业：供命令行和桌面端共用。"""
from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from audioqa.detect.pipeline import analyze_library
from audioqa.errors import ScanCancelled
from audioqa.io import ensure_separate_output
from audioqa.models import FileResult, Finding, RepairResult
from audioqa.repair.engine import repair_library
from audioqa.report import build_report, write_csv, write_html, write_json
from audioqa.spec import load_spec

ProgressFn = Callable[[str, int, int, str], None]
CancelFn = Callable[[], bool]


@dataclass
class JobOutcome:
    report: dict
    results: list[FileResult]
    library_findings: list[Finding]
    repairs: list[RepairResult] = field(default_factory=list)
    cancelled: bool = False
    output: Path | None = None


def resolve_spec(spec: dict | None = None, spec_path: Path | None = None) -> dict:
    if spec is not None:
        return spec
    return load_spec(spec_path)


def run_job(
    library: Path,
    output: Path,
    *,
    spec: dict | None = None,
    spec_path: Path | None = None,
    repair: bool = False,
    workers: int = 4,
    progress: ProgressFn | None = None,
    cancel: CancelFn | None = None,
    selected: set[str] | None = None,
    write_reports: bool = True,
    cache: dict | None = None,
    files=None,
) -> JobOutcome:
    library = Path(library)
    output = Path(output)
    ensure_separate_output(library, output)
    resolved = resolve_spec(spec, spec_path)
    output.mkdir(parents=True, exist_ok=True)

    def scan_progress(done: int, total: int, name: str) -> None:
        if progress:
            progress("scan", done, total, name)

    results, library_findings = analyze_library(
        library,
        resolved,
        workers=workers,
        progress=scan_progress,
        cancel=cancel,
        files=files,
        cache=cache,
    )
    repairs: list[RepairResult] = []
    if repair:
        def repair_progress(done: int, total: int, name: str) -> None:
            if progress:
                progress("repair", done, total, name)

        repairs = repair_library(
            results,
            library,
            output / "repaired",
            resolved,
            progress=repair_progress,
            cancel=cancel,
            selected=selected,
        )
        before_root = output / "before"
        for item in repairs:
            if not item.written:
                continue
            source = Path(item.source)
            target = before_root / item.file
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    report = build_report(library, resolved, results, library_findings, repairs)
    if write_reports:
        write_json(report, output / "report.json")
        write_csv(report, output / "report.csv")
        write_html(report, output / "report.html")
        if repair:
            write_html(report, output / "compare.html")
    return JobOutcome(
        report=report,
        results=results,
        library_findings=library_findings,
        repairs=repairs,
        cancelled=False,
        output=output,
    )


def run_repair_from_results(
    library: Path,
    output: Path,
    results: list[FileResult],
    library_findings: list[Finding],
    spec: dict,
    *,
    progress: ProgressFn | None = None,
    cancel: CancelFn | None = None,
    selected: set[str] | None = None,
) -> JobOutcome:
    """在已有扫描结果上执行修复，不再重新检测。"""
    library = Path(library)
    output = Path(output)
    ensure_separate_output(library, output)
    output.mkdir(parents=True, exist_ok=True)

    def repair_progress(done: int, total: int, name: str) -> None:
        if progress:
            progress("repair", done, total, name)

    repairs = repair_library(
        results,
        library,
        output / "repaired",
        spec,
        progress=repair_progress,
        cancel=cancel,
        selected=selected,
    )
    before_root = output / "before"
    for item in repairs:
        if not item.written:
            continue
        source = Path(item.source)
        target = before_root / item.file
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    report = build_report(library, spec, results, library_findings, repairs)
    write_json(report, output / "report.json")
    write_csv(report, output / "report.csv")
    write_html(report, output / "report.html")
    write_html(report, output / "compare.html")
    return JobOutcome(
        report=report,
        results=results,
        library_findings=library_findings,
        repairs=repairs,
        output=output,
    )


__all__ = [
    "JobOutcome",
    "ScanCancelled",
    "resolve_spec",
    "run_job",
    "run_repair_from_results",
]
