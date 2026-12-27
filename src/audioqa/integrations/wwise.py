"""Wwise 集成占位。后续在此读取工程 Originals 与转换设置。"""
from __future__ import annotations

from pathlib import Path

from audioqa.integrations.base import registry


class WwiseIntegration:
    name = "wwise"

    def discover_assets(self, project_root: Path) -> list[Path]:
        raise NotImplementedError("Wwise 集成尚未实现，请先对 Originals 目录运行扫描")

    def read_import_settings(self, asset: Path) -> dict:
        raise NotImplementedError("Wwise 集成尚未实现")

    def apply_import_settings(self, asset: Path, settings: dict) -> None:
        raise NotImplementedError("Wwise 集成尚未实现")


registry.register(WwiseIntegration())
