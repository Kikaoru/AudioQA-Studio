"""引擎与中间件集成。

Phase 1 扫描 Unity Assets、Unreal 工程与外部源音频、Wwise Originals、
FMOD Studio 音频资产。无法解析的专有格式标记为 unsupported。
编辑器插件、WAAPI 与 FMOD Studio API 写回接口保留给后续适配器。
"""
from audioqa.integrations.base import EngineIntegration, IntegrationRegistry, registry
from audioqa.integrations import fmod, unity, unreal, wwise

__all__ = [
    "EngineIntegration",
    "IntegrationRegistry",
    "registry",
    "unity",
    "unreal",
    "wwise",
    "fmod",
]
