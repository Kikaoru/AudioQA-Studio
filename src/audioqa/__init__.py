"""AudioQA：游戏音频资产质量检测与修复。"""

def _read_version() -> str:
    from pathlib import Path

    for candidate in (Path(__file__).resolve().parents[2] / "VERSION", Path(__file__).resolve().parent / "VERSION"):
        if candidate.exists():
            return candidate.read_text(encoding="utf-8").strip()
    return "10.0.0"


__version__ = _read_version()
