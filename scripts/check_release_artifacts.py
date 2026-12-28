"""Check release artifacts and write SHA256SUMS.txt."""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

REQUIRED = [
    "AudioQA-Studio-10.0.0-win-x64-portable.zip",
    "AudioQA-Studio-10.0.0-win-x64-setup.exe",
]


def main() -> int:
    dist = Path("dist")
    missing = [name for name in REQUIRED if not (dist / name).exists()]
    if missing:
        print("missing artifacts:", ", ".join(missing), file=sys.stderr)
        return 1
    lines = []
    for name in REQUIRED:
        path = dist / name
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        lines.append(f"{digest}  {name}")
        if path.stat().st_size > 50 * 1024 * 1024:
            print(f"{name} is larger than 50 MB and must not be committed", file=sys.stderr)
    (dist / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote dist/SHA256SUMS.txt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
