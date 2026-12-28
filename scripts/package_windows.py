"""Build the Windows onedir app and portable zip. Must run on Windows."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
APP_DIR = DIST / "AudioQA-Studio"
PORTABLE = DIST / "AudioQA-Studio-10.0.0-win-x64-portable.zip"


def main() -> int:
    if sys.platform != "win32":
        print("Windows packaging is unverified on this host: not win32", file=sys.stderr)
        return 2
    sys.path.insert(0, str(ROOT / "src"))
    from audioqa.agent.registry import export_schemas

    schema_path = ROOT / "src" / "audioqa" / "agent" / "tool_schemas.json"
    schema_path.write_text(json.dumps(export_schemas(), indent=2), encoding="utf-8")
    subprocess.check_call([sys.executable, "-m", "PyInstaller", str(ROOT / "packaging" / "audioqa-studio.spec")], cwd=ROOT)
    exe = APP_DIR / "AudioQA-Studio.exe"
    if not exe.exists():
        print("AudioQA-Studio.exe was not produced", file=sys.stderr)
        return 1
    if PORTABLE.exists():
        PORTABLE.unlink()
    with zipfile.ZipFile(PORTABLE, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in APP_DIR.rglob("*"):
            if path.is_file():
                archive.write(path, Path("AudioQA-Studio") / path.relative_to(APP_DIR))
    digest = hashlib.sha256(PORTABLE.read_bytes()).hexdigest()
    (DIST / "SHA256SUMS.portable.txt").write_text(f"{digest}  {PORTABLE.name}\n", encoding="utf-8")
    print(f"wrote {PORTABLE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
