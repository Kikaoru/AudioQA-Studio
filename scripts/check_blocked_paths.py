#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

BLOCKED = {".venv", "venv", "build", "dist", "CMakeFiles", "__pycache__"}


def main(argv: list[str]) -> int:
    failed = False
    for name in argv:
        parts = set(Path(name).parts)
        if parts & BLOCKED:
            print(f"{name} is a blocked environment or build path")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
