"""Shared helpers for engine project audio discovery."""
from __future__ import annotations

from pathlib import Path

from audioqa.io import discover_audio, is_unsupported_engine_path


def existing_dirs(root: Path, names: list[str]) -> list[Path]:
    found = []
    for name in names:
        path = root / name
        if path.is_dir():
            found.append(path)
    return found


def collect_audio(roots: list[Path], *, include_unsupported: bool = True) -> list[Path]:
    files: list[Path] = []
    seen: set[Path] = set()
    for root in roots:
        if not root.exists():
            continue
        for path in discover_audio(root, include_unsupported=include_unsupported):
            resolved = path.resolve()
            if resolved not in seen:
                seen.add(resolved)
                files.append(path)
        if include_unsupported:
            for path in sorted(root.rglob("*")):
                if path.is_file() and is_unsupported_engine_path(path):
                    resolved = path.resolve()
                    if resolved not in seen:
                        seen.add(resolved)
                        files.append(path)
    return files


def unsupported_record(path: Path) -> dict:
    return {
        "path": str(path),
        "supported": False,
        "reason": f"Proprietary or engine package format {path.suffix} cannot be decoded",
        "settings": {},
    }
