"""集成接口。实现类负责把引擎项目中的音频资产交给核心扫描器。"""
from __future__ import annotations

from pathlib import Path
from typing import Protocol


class EngineIntegration(Protocol):
    name: str

    def discover_assets(self, project_root: Path) -> list[Path]:
        """返回该引擎项目中需要检测的音频文件。"""

    def read_import_settings(self, asset: Path) -> dict:
        """读取引擎侧导入设置，例如采样率、压缩格式、声道。"""

    def apply_import_settings(self, asset: Path, settings: dict) -> None:
        """把修复后的建议写回引擎导入设置。不得改写原始音频。"""

    def editor_plugin_interface(self) -> dict:
        """预留给 Unity Editor、Unreal、WAAPI、FMOD Studio API 的适配器描述。"""
        return {"status": "reserved"}


class IntegrationRegistry:
    def __init__(self) -> None:
        self._items: dict[str, EngineIntegration] = {}

    def register(self, integration: EngineIntegration) -> None:
        self._items[integration.name] = integration

    def get(self, name: str) -> EngineIntegration:
        if name not in self._items:
            raise KeyError(f"未注册集成: {name}")
        return self._items[name]

    def names(self) -> list[str]:
        return sorted(self._items)


registry = IntegrationRegistry()
