"""修复入口。原始文件只读，结果写入独立目录。"""
from audioqa.repair.engine import repair_library

__all__ = ["repair_library"]
