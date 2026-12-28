# -*- mode: python ; coding: utf-8 -*-
# Windows onedir package for AudioQA Studio.
# Build on Windows:
#   pyinstaller packaging/audioqa-studio.spec

from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
native_binaries = []
for candidate in (
    ROOT / "src" / "audioqa" / "dsp" / "_native.pyd",
    ROOT / "src" / "audioqa" / "dsp" / "_native.so",
    ROOT / "native" / "build" / "Release" / "_native.pyd",
    ROOT / "native" / "build" / "_native.pyd",
):
    if candidate.exists():
        native_binaries.append((str(candidate), "audioqa/dsp"))

a = Analysis(
    [str(ROOT / "src" / "audioqa" / "studio" / "app.py")],
    pathex=[str(ROOT / "src")],
    binaries=native_binaries,
    datas=[
        (str(ROOT / "src" / "audioqa" / "data" / "default_spec.json"), "audioqa/data"),
        (str(ROOT / "specs" / "default.json"), "specs"),
        (str(ROOT / "VERSION"), "."),
        (str(ROOT / "src" / "audioqa" / "agent" / "registry.py"), "audioqa/agent"),
        (str(ROOT / "src" / "audioqa" / "agent" / "tool_schemas.json"), "audioqa/agent"),
        (str(ROOT / "src" / "audioqa" / "profiles"), "audioqa/profiles"),
    ],
    hiddenimports=[
        "audioqa.cli",
        "audioqa.studio.app",
        "audioqa.agent.registry",
        "audioqa.agent.loop",
        "audioqa.llm.client",
        "audioqa.realtime.engine",
        "soundfile",
        "scipy.signal",
        "PySide6.QtMultimedia",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["venv", ".venv"],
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
