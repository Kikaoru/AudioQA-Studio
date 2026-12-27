"""In-memory studio session: library, spec, scan results, repair selection."""
from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

from audioqa.assets.library import AssetLibrary
from audioqa.demo import write_demo_library
from audioqa.io import discover_audio, ensure_separate_output
from audioqa.jobs import JobOutcome, run_job, run_repair_from_results
from audioqa.models import FileResult, Finding, RepairResult
from audioqa.repair.planner import plan_file, preview_plan
from audioqa.spec import default_spec_dict, load_spec
from audioqa.storage.db import ProjectStore


class Session:
    def __init__(self) -> None:
        self.library: Path | None = None
        self.output: Path | None = None
        self.spec_path: Path | None = None
        self.spec: dict = default_spec_dict()
        self.spec_dirty = False
        self.discovered: list[Path] = []
        self.results: list[FileResult] = []
        self.library_findings: list[Finding] = []
        self.repairs: list[RepairResult] = []
        self.report: dict | None = None
        self.repair_include: set[str] = set()
        self.workers = 4
        self.asset_library: AssetLibrary | None = None
        self.store: ProjectStore | None = None
        self.incremental = True

    def open_library(self, path: Path) -> int:
        path = Path(path).resolve()
        if not path.exists():
            raise FileNotFoundError(str(path))
        self.library = path
        self.discovered = discover_audio(path, include_unsupported=True)
        if self.store is not None:
            self.store.close()
        store_path = (path.parent if path.is_file() else path.parent) / f".audioqa_{path.name}.sqlite"
        self.store = ProjectStore(store_path)
        self.asset_library = AssetLibrary(path if path.is_dir() else path.parent, self.store)
        self.asset_library.import_path(path)
        self.asset_library.save_project({"spec": self.spec})
        self.results = []
        self.library_findings = []
        self.repairs = []
        self.report = None
        self.repair_include = set()
        return len(self.discovered)

    def close_library(self) -> None:
        self.library = None
        self.asset_library = None
        if self.store is not None:
            self.store.close()
            self.store = None
        self.discovered = []
        self.results = []
        self.library_findings = []
        self.repairs = []
        self.report = None
        self.repair_include = set()

    def set_output(self, path: Path) -> None:
        path = Path(path)
        if self.library is not None:
            ensure_separate_output(self.library, path)
        self.output = path

    def load_spec_file(self, path: Path) -> None:
        self.spec = load_spec(path)
        self.spec_path = Path(path)
        self.spec_dirty = False

    def save_spec_file(self, path: Path | None = None) -> Path:
        target = Path(path) if path is not None else self.spec_path
        if target is None:
            raise ValueError("No specification path")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(self.spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self.spec_path = target
        self.spec_dirty = False
        return target

    def replace_spec(self, spec: dict) -> None:
        self.spec = deepcopy(spec)
        self.spec_dirty = True

    def reset_spec(self) -> None:
        self.spec = default_spec_dict()
        self.spec_dirty = True

    def result_map(self) -> dict[str, FileResult]:
        return {item.metrics.relative_path: item for item in self.results}

    def finding_count(self) -> int:
        return sum(len(item.findings) for item in self.results) + len(self.library_findings)

    def error_count(self) -> int:
        file_errors = sum(
            1
            for item in self.results
            for finding in item.findings
            if finding.severity == "error"
        )
        lib_errors = sum(1 for item in self.library_findings if item.severity == "error")
        return file_errors + lib_errors

    def rebuild_repair_include(self) -> None:
        selected: set[str] = set()
        for result in self.results:
            if plan_file(result, self.spec):
                selected.add(result.metrics.relative_path)
        self.repair_include = selected

    def repair_plan_rows(self) -> list[dict]:
        rows = []
        for result in self.results:
            actions = plan_file(result, self.spec)
            if not actions:
                continue
            rows.append({
                "file": result.metrics.relative_path,
                "include": result.metrics.relative_path in self.repair_include,
                "operations": [action.operation for action in actions],
                "reasons": [action.reason for action in actions],
                "findings": [finding for finding in result.findings if finding.repairable and finding.repair],
            })
        return rows

    def preview_repair(self) -> list[dict]:
        return preview_plan(self.results, self.spec, self.repair_include)

    def scan(self, progress=None, cancel=None) -> JobOutcome:
        if self.library is None:
            raise RuntimeError("No library")
        if self.output is None:
            raise RuntimeError("No output")
        cache = None
        if self.incremental and self.results:
            cache = {item.metrics.relative_path: item for item in self.results}
        outcome = run_job(
            self.library,
            self.output,
            spec=self.spec,
            repair=False,
            workers=self.workers,
            progress=progress,
            cancel=cancel,
            cache=cache,
        )
        self._apply_outcome(outcome, repaired=False)
        if self.store is not None:
            self.store.save_scan(outcome.report, self.spec.get("name"))
            self.store.set_meta("spec", self.spec)
        if self.asset_library is not None:
            for item in self.results:
                status = "error" if any(f.severity == "error" for f in item.findings) else (
                    "issue" if item.findings else "clean"
                )
                self.asset_library.update_from_metrics(
                    item.metrics.relative_path, item.metrics.to_dict(), status
                )
        return outcome

    def repair(self, progress=None, cancel=None, selected: set[str] | None = None) -> JobOutcome:
        if self.library is None:
            raise RuntimeError("No library")
        if self.output is None:
            raise RuntimeError("No output")
        if not self.results:
            raise RuntimeError("Scan required")
        chosen = selected if selected is not None else set(self.repair_include)
        outcome = run_repair_from_results(
            self.library,
            self.output,
            self.results,
            self.library_findings,
            self.spec,
            progress=progress,
            cancel=cancel,
            selected=chosen,
        )
        self._apply_outcome(outcome, repaired=True)
        return outcome

    def generate_demo(self, path: Path) -> Path:
        return write_demo_library(Path(path))

    def _apply_outcome(self, outcome: JobOutcome, *, repaired: bool) -> None:
        self.results = outcome.results
        self.library_findings = outcome.library_findings
        self.report = outcome.report
        if repaired:
            self.repairs = outcome.repairs
        else:
            self.repairs = []
            self.rebuild_repair_include()
