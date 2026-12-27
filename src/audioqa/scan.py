"""库扫描编排：检测、报告，以及可选修复。"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from audioqa.jobs import run_job


def run_scan(
    library: Path,
    output: Path,
    *,
    spec_path: Path | None = None,
    spec: dict | None = None,
    repair: bool = False,
    workers: int = 4,
    progress: Callable[[int, int, str], None] | None = None,
    cancel: Callable[[], bool] | None = None,
    files=None,
    cache=None,
) -> dict:
    def cli_progress(done: int, total: int, name: str) -> None:
        if progress:
            progress(done, total, name)
        elif total >= 20:
            print(f"[{done}/{total}] {name}", flush=True)

    def job_progress(stage: str, done: int, total: int, name: str) -> None:
        if stage == "scan":
            cli_progress(done, total, name)
        elif progress:
            progress(done, total, name)

    outcome = run_job(
        library,
        output,
        spec=spec,
        spec_path=spec_path,
        repair=repair,
        workers=workers,
        progress=job_progress,
        cancel=cancel,
        files=files,
        cache=cache,
    )
    return outcome.report
