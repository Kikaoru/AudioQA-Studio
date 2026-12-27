@echo off
setlocal
cd /d %~dp0\..
python scripts\build_native.py
if errorlevel 1 exit /b 1
python -m pip install -e ".[dev]"
echo Native build finished.
