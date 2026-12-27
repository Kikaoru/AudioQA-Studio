"""引擎与中间件集成扩展点。

当前版本只定义发现资产与读取导入设置的接口。Unity、Unreal Engine、
Wwise、FMOD 的具体实现留待后续接入，核心检测与修复不依赖这些模块。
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
