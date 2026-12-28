# Release

Version 10.0.0 is prepared in source. This Linux host did not build or test the Windows packages.

## Artifacts

- Portable zip: `AudioQA-Studio-10.0.0-win-x64-portable.zip`
- Installer: `AudioQA-Studio-10.0.0-win-x64-setup.exe`
- Checksums: `SHA256SUMS.txt`

The portable zip must start `AudioQA-Studio.exe` without a user-installed Python. The installer should offer a path, Start Menu entry, optional desktop shortcut, uninstall, version, and optional keep-config.

## Windows build checklist

Run these on Windows 11 x64. They were not run here.

1. Install Python 3.12, CMake, a C++ compiler, and Inno Setup.
2. `python -m pip install -e ".[dev,packaging]"`
3. `python scripts/build_native.py`
4. `python scripts/run_cpp_tests.py`
5. `python -m pytest -q`
6. `python scripts/package_windows.py`
7. Confirm `dist/AudioQA-Studio/AudioQA-Studio.exe` starts on a clean machine without Python.
8. `iscc packaging\windows_installer.iss`
9. `python scripts/check_release_artifacts.py`
10. Confirm the installer, uninstall, and optional keep-config.

Do not ship `.venv`. Do not put API keys in the package.

## GitHub Release

`.github/workflows/release.yml` runs on `workflow_dispatch` or a `v*` tag. It builds, tests, packages, writes checksums, and creates a **draft** release. This tree did not create a tag, push, or public release.
