# -*- mode: python ; coding: utf-8 -*-
# Windows executable packaging for AudioQA Studio.
# Build on Windows:
#   pyinstaller packaging/audioqa-studio.spec

from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent

a = Analysis(
    [str(ROOT / "src" / "audioqa" / "studio" / "app.py")],
    pathex=[str(ROOT / "src")],
    binaries=[],
    datas=[
        (str(ROOT / "src" / "audioqa" / "data" / "default_spec.json"), "audioqa/data"),
        (str(ROOT / "specs" / "default.json"), "specs"),
    ],
    hiddenimports=[
        "audioqa.cli",
        "audioqa.studio.app",
        "soundfile",
        "scipy.signal",
        "PySide6.QtMultimedia",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AudioQA-Studio",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="AudioQA-Studio",
)
