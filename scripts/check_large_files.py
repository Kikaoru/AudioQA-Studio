#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

LIMIT = 50 * 1024 * 1024


def main(argv: list[str]) -> int:
    failed = False
    for name in argv:
        path = Path(name)
        if path.is_file() and path.stat().st_size > LIMIT:
            print(f"{path} is larger than 50 MB")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
