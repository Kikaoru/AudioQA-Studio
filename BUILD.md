# Build

## Python package

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

On Windows PowerShell use `.venv\Scripts\Activate.ps1`.

## Native engine

Requirements: CMake 3.16+, a C++17 compiler, Python development headers, and pybind11.

Linux / macOS:

```bash
python scripts/build_native.py
```

The script configures `native/`, builds Release, and copies `_native` next to the Python DSP package.

Windows:

```bat
scripts\build_windows.bat
```

or:

```powershell
python scripts\build_native.py
```

CMake presets live in `native/CMakePresets.json`. The Linux preset uses Unix Makefiles. The Windows preset uses Visual Studio 17 2022 x64.

Manual CMake:

```bash
cmake -S native -B native/build -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++
cmake --build native/build --config Release
```

If `c++` points at a Clang install without libstdc++, set `CXX=g++` or pass `CMAKE_CXX_COMPILER`.

The native library links pthread, dl, and libm on Unix, and winmm plus ole32 on Windows. miniaudio is a vendored header; no extra audio SDK is required to compile.

## Load the extension

The backend looks for:

1. `audioqa.dsp._native`
2. `native/build/_native`
3. the current working directory build folder

If none load, `auto` and a failed `native` request fall back to Python and report the active backend. Real-time monitoring requires the native extension.

## Run

```bash
audioqa-studio
audioqa devices --probe
audioqa monitor --seconds 1
```

## Tests

```bash
python scripts/run_cpp_tests.py
QT_QPA_PLATFORM=offscreen python -m pytest -q
```

On Windows, run the same Python commands from PowerShell. CI installs Qt runtime libraries on Ubuntu and uses the offscreen platform.

## Notes

- Do not commit `.venv`, `build`, `CMakeFiles`, `.so`, `.dll`, `.pdb`, or object files.
- Do not add files larger than 50 MB.
- CI builds the extension on Ubuntu and Windows. One CI run is not a cross-platform performance measurement.
- Hardware audio tests need a real device and are not part of the default CI synthetic path.
