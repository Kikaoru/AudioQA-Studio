#!/usr/bin/env python3
"""Configure and build the native DSP extension."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native"
BUILD = NATIVE / "build"


def main() -> int:
    BUILD.mkdir(parents=True, exist_ok=True)
    cmake = shutil.which("cmake")
    if not cmake:
        print("cmake is required", file=sys.stderr)
        return 1
    compiler = os.environ.get("CXX") or shutil.which("g++") or shutil.which("c++")
    configure = [
        cmake,
        "-S",
        str(NATIVE),
        "-B",
        str(BUILD),
        "-DCMAKE_BUILD_TYPE=Release",
        f"-DPython3_EXECUTABLE={sys.executable}",
    ]
    if compiler:
        configure.append(f"-DCMAKE_CXX_COMPILER={compiler}")
    subprocess.check_call(configure)
    jobs = os.environ.get("AUDIOQA_BUILD_JOBS") or str(os.cpu_count() or 2)
    subprocess.check_call([cmake, "--build", str(BUILD), "--config", "Release", "-j", jobs])
    built = list(BUILD.glob("_native*.so")) + list(BUILD.glob("_native*.pyd")) + list(BUILD.glob("Release/_native*.pyd"))
    if not built:
        print("native module was not produced", file=sys.stderr)
        return 1
    dest_dir = ROOT / "src" / "audioqa" / "dsp"
    dest = dest_dir / built[0].name
    shutil.copy2(built[0], dest)
    print(f"built {built[0]}")
    print(f"copied {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
