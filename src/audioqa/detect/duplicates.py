"""重复音频：文件哈希与解码后 PCM 哈希。"""
from __future__ import annotations

from collections import defaultdict

from audioqa.models import SEVERITY_WARNING, FileResult, Finding


def detect_library(results: list[FileResult]) -> tuple[list[Finding], list[Finding]]:
    """返回库级摘要与逐文件重复标记。"""
    library: list[Finding] = []
    per_file: list[Finding] = []
    by_file: dict[str, list[str]] = defaultdict(list)
    by_pcm: dict[str, list[str]] = defaultdict(list)
    for item in results:
        metrics = item.metrics
        if not metrics.readable:
            continue
        if metrics.sha256:
            by_file[metrics.sha256].append(metrics.relative_path)
        if metrics.pcm_sha256:
            by_pcm[metrics.pcm_sha256].append(metrics.relative_path)

    reported: set[tuple[str, ...]] = set()
    for digest, paths in by_file.items():
        unique = tuple(sorted(set(paths)))
        if len(unique) < 2:
            continue
        reported.add(unique)
        library.append(Finding(
            code="duplicate",
            severity=SEVERITY_WARNING,
            message=f"{len(unique)} 个文件字节完全相同：{', '.join(unique)}",
            file=None,
            metrics={"sha256": digest, "group": list(unique), "kind": "bytes"},
            repairable=False,
        ))
        for path in unique:
            per_file.append(Finding(
                code="duplicate",
                severity=SEVERITY_WARNING,
                message=f"与 {len(unique) - 1} 个文件字节完全相同",
                file=path,
                metrics={"sha256": digest, "group": list(unique), "kind": "bytes"},
                repairable=False,
            ))
    for digest, paths in by_pcm.items():
        unique = tuple(sorted(set(paths)))
        if len(unique) < 2 or unique in reported:
            continue
        library.append(Finding(
            code="duplicate",
            severity=SEVERITY_WARNING,
            message=f"{len(unique)} 个文件解码后内容相同：{', '.join(unique)}",
            file=None,
            metrics={"pcm_sha256": digest, "group": list(unique), "kind": "pcm"},
            repairable=False,
        ))
        for path in unique:
            per_file.append(Finding(
                code="duplicate",
                severity=SEVERITY_WARNING,
                message=f"与 {len(unique) - 1} 个文件解码后内容相同",
                file=path,
                metrics={"pcm_sha256": digest, "group": list(unique), "kind": "pcm"},
                repairable=False,
            ))
    return library, per_file
