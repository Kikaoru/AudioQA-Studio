"""Unity 集成占位。后续在此解析 .meta 与 AudioClip 导入设置。"""
from __future__ import annotations

from pathlib import Path

from audioqa.integrations.base import registry


class UnityIntegration:
    name = "unity"

    def discover_assets(self, project_root: Path) -> list[Path]:
        raise NotImplementedError("Unity 集成尚未实现，请先对导出的音频目录运行扫描")

    def read_import_settings(self, asset: Path) -> dict:
        raise NotImplementedError("Unity 集成尚未实现")

    def apply_import_settings(self, asset: Path, settings: dict) -> None:
        raise NotImplementedError("Unity 集成尚未实现")


registry.register(UnityIntegration())
