"""检测与修复报告：JSON 与可试听对比的 HTML。"""
from __future__ import annotations

import html
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from audioqa.models import FileResult, Finding, RepairResult


def build_report(
    library_root: Path,
    spec: dict,
    results: list[FileResult],
    library_findings: list[Finding],
    repairs: list[RepairResult] | None = None,
) -> dict[str, Any]:
    file_findings = [finding for item in results for finding in item.findings]
    all_findings = file_findings + library_findings
    counts = Counter(item.code for item in all_findings)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "library_root": str(library_root),
        "spec_name": spec.get("name"),
        "file_count": len(results),
        "readable_count": sum(1 for item in results if item.metrics.readable),
        "finding_count": len(all_findings),
        "finding_counts": dict(counts),
        "library_findings": [item.to_dict() for item in library_findings],
        "files": [item.to_dict() for item in results],
        "repairs": [item.to_dict() for item in (repairs or [])],
    }


def write_json(report: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def write_html(report: dict[str, Any], path: Path, compare_dir: Path | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for item in report["files"]:
        metrics = item["metrics"]
        findings = item["findings"]
        codes = ", ".join(sorted({f["code"] for f in findings})) or "通过"
        rows.append(
            "<tr>"
            f"<td>{html.escape(metrics['relative_path'])}</td>"
            f"<td>{metrics.get('sample_rate') or '-'}</td>"
            f"<td>{metrics.get('bit_depth') or '-'}</td>"
            f"<td>{metrics.get('channels') or '-'}</td>"
            f"<td>{_fmt(metrics.get('loudness_lufs'))}</td>"
            f"<td>{html.escape(codes)}</td>"
            "</tr>"
        )
    library_rows = "".join(
        f"<li><strong>{html.escape(f['code'])}</strong> — {html.escape(f['message'])}</li>"
        for f in report.get("library_findings", [])
    ) or "<li>无库级问题</li>"
    repair_blocks = []
    for repair in report.get("repairs", []):
        if not repair.get("written"):
            continue
        before_copy = path.parent / "before" / repair["file"]
        source = str(before_copy) if before_copy.exists() else repair["source"]
        output = repair["output"]
        rel_before = _rel_audio(source, path.parent)
        rel_after = _rel_audio(output, path.parent)
        actions = ", ".join(a["operation"] for a in repair.get("actions", []))
        repair_blocks.append(
            "<section class='compare'>"
            f"<h3>{html.escape(repair['file'])}</h3>"
            f"<p>修复步骤：{html.escape(actions)}</p>"
            "<div class='players'>"
            f"<div><p>修复前</p><audio controls src='{html.escape(rel_before)}'></audio></div>"
            f"<div><p>修复后</p><audio controls src='{html.escape(rel_after)}'></audio></div>"
            "</div>"
            f"<p>修复前响度 {_fmt(repair.get('before', {}).get('loudness_lufs'))} LUFS，"
            f"修复后 {_fmt(repair.get('after', {}).get('loudness_lufs'))} LUFS</p>"
            "</section>"
        )
    counts = "".join(
        f"<li>{html.escape(code)}：{count}</li>"
        for code, count in sorted(report.get("finding_counts", {}).items())
    ) or "<li>未发现问题</li>"
    body = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8"/>
  <title>AudioQA 检测报告</title>
  <style>
    body {{ font-family: sans-serif; margin: 24px; color: #1f2933; }}
    table {{ border-collapse: collapse; width: 100%; }}
    th, td {{ border: 1px solid #d9e2ec; padding: 6px 8px; text-align: left; }}
    th {{ background: #f0f4f8; }}
    .compare {{ border: 1px solid #d9e2ec; padding: 12px; margin: 12px 0; }}
    .players {{ display: flex; gap: 24px; flex-wrap: wrap; }}
    audio {{ width: 280px; }}
  </style>
</head>
<body>
  <h1>AudioQA 检测报告</h1>
  <p>资产库：{html.escape(report.get("library_root", ""))}</p>
  <p>规格：{html.escape(str(report.get("spec_name") or ""))}</p>
  <p>文件 {report.get("file_count", 0)} 个，可读 {report.get("readable_count", 0)} 个，问题 {report.get("finding_count", 0)} 条。</p>
  <h2>问题统计</h2>
  <ul>{counts}</ul>
  <h2>库级问题</h2>
  <ul>{library_rows}</ul>
  <h2>文件明细</h2>
  <table>
    <thead><tr><th>文件</th><th>采样率</th><th>位深</th><th>声道</th><th>LUFS</th><th>问题</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table>
  <h2>修复前后试听</h2>
  {''.join(repair_blocks) or "<p>本次没有写出修复文件。</p>"}
</body>
</html>
"""
    path.write_text(body, encoding="utf-8")


def _fmt(value: Any) -> str:
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


def _rel_audio(target: str, report_dir: Path) -> str:
    try:
        return Path(target).resolve().relative_to(report_dir.resolve()).as_posix()
    except ValueError:
        return Path(target).resolve().as_uri()
