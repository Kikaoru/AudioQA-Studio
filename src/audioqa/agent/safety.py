"""Path and permission checks for agent tools."""
from __future__ import annotations

import tempfile
from pathlib import Path

from audioqa.llm.store import home_dir

BLOCKED_TOOLS = {"shell", "exec", "eval", "system", "run_code", "python", "delete", "unlink", "rm"}
SYSTEM_PREFIXES = (
    Path("/etc"),
    Path("/usr"),
    Path("/bin"),
    Path("/sbin"),
    Path("/boot"),
    Path("/dev"),
    Path("/proc"),
    Path("/sys"),
    Path("C:/Windows"),
    Path("C:/Program Files"),
)


def _unresolved(path: str | Path) -> Path:
    return Path(path).expanduser()


def _has_escape(path: str | Path) -> bool:
    return ".." in _unresolved(path).parts


def _is_system_path(target: Path) -> bool:
    resolved = target.resolve()
    for prefix in SYSTEM_PREFIXES:
        try:
            resolved.relative_to(prefix)
            return True
        except ValueError:
            continue
    return False


def allowed_roots(source: str | Path | None = None) -> list[Path]:
    roots = [Path.cwd().resolve(), home_dir().resolve(), Path(tempfile.gettempdir()).resolve()]
    if source is not None:
        src = Path(source).expanduser()
        roots.append(src.resolve().parent if src.exists() or src.parent.exists() else src.parent)
    return roots


def _under_allowed(target: Path, source: str | Path | None = None) -> bool:
    resolved = target.resolve()
    for root in allowed_roots(source):
        try:
            resolved.relative_to(root)
            return True
        except ValueError:
            continue
    return False


def resolve_existing(path: str | Path) -> Path:
    if _has_escape(path):
        raise ValueError("path escape is not allowed")
    target = _unresolved(path).resolve()
    if not target.exists():
        raise ValueError(f"path does not exist: {target}")
    return target


def resolve_output(
    path: str | Path,
    source: str | Path | None = None,
    confirm_escape: bool = False,
) -> Path:
    if _has_escape(path) and not confirm_escape:
        raise ValueError("path escape is not allowed")
    target = _unresolved(path).resolve()
    if source is not None and target == Path(source).expanduser().resolve():
        raise ValueError("refusing to overwrite the original file")
    if _is_system_path(target):
        raise ValueError("refusing to write into a system directory")
    if not confirm_escape and not _under_allowed(target, source):
        raise ValueError("path escape is not allowed")
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def reject_blocked(name: str) -> None:
    if name in BLOCKED_TOOLS:
        raise ValueError(f"tool is not allowed: {name}")
