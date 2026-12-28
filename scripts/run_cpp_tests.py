"""Locate and run the native C++ test binary on Linux, macOS, or Windows."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

CANDIDATES = [
    Path("native/build/audioqa_native_tests"),
    Path("native/build/Release/audioqa_native_tests.exe"),
    Path("native/build/audioqa_native_tests.exe"),
]


def main() -> int:
    for path in CANDIDATES:
        if path.exists():
            return subprocess.call([str(path)])
    print("native test binary not found", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
