"""Unreal Engine 集成占位。后续在此对接 Content 目录与 SoundWave 设置。"""
from __future__ import annotations

from pathlib import Path

from audioqa.integrations.base import registry


class UnrealIntegration:
    name = "unreal"

    def discover_assets(self, project_root: Path) -> list[Path]:
        raise NotImplementedError("Unreal Engine 集成尚未实现，请先对导出的音频目录运行扫描")

    def read_import_settings(self, asset: Path) -> dict:
        raise NotImplementedError("Unreal Engine 集成尚未实现")

    def apply_import_settings(self, asset: Path, settings: dict) -> None:
        raise NotImplementedError("Unreal Engine 集成尚未实现")


registry.register(UnrealIntegration())
