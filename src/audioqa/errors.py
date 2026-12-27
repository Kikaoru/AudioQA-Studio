"""扫描与修复流程中的可恢复错误。"""
from __future__ import annotations


class AudioQAError(Exception):
    """AudioQA 流程错误。"""


class ScanCancelled(AudioQAError):
    """用户取消了正在进行的扫描或修复。"""


class OutputPathError(AudioQAError):
    """输出目录会覆盖或污染源库。"""
