"""FMOD 集成占位。后续在此读取 Studio 工程中的音频资产。"""
from __future__ import annotations

from pathlib import Path

from audioqa.integrations.base import registry


class FmodIntegration:
    name = "fmod"

    def discover_assets(self, project_root: Path) -> list[Path]:
        raise NotImplementedError("FMOD 集成尚未实现，请先对音频资产目录运行扫描")

    def read_import_settings(self, asset: Path) -> dict:
        raise NotImplementedError("FMOD 集成尚未实现")

    def apply_import_settings(self, asset: Path, settings: dict) -> None:
        raise NotImplementedError("FMOD 集成尚未实现")


registry.register(FmodIntegration())
