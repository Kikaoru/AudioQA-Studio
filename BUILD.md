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

## Load the extension

The backend looks for:

1. `audioqa.dsp._native`
2. `native/build/_native`
3. the current working directory build folder

If none load, `auto` and a failed `native` request fall back to Python and report the active backend.

## Tests

```bash
./native/build/audioqa_native_tests
python -m pytest -q
```

## Notes

- Do not commit `.venv`, `build`, `CMakeFiles`, `.so`, `.dll`, `.pdb`, or object files.
- Do not add files larger than 50 MB.
- CI builds the extension on Ubuntu. One CI run is not a cross-platform performance measurement.
