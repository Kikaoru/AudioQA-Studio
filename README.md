# AudioQA Studio

AudioQA Studio is a desktop and command-line tool for checking game audio assets and writing repaired copies without modifying the original files. Version 8 keeps the V7 library, detection, repair, CLI, and studio workflow, and adds a native C++ DSP engine with a Python reference backend.

## What it checks

For readable audio files, AudioQA measures and reports:

- Clipping, DC offset, silence, noise floor, peak, RMS, LUFS, and true peak
- Sample rate, bit depth, and channels
- 50/60 Hz hum candidates
- Duplicates and corrupted files
- Loop seam continuity
- Phase correlation
- Decoded memory estimate
- File naming and container rules

Each check row includes the metric, measured value, allowed threshold, severity, location when applicable, and a suggested repair. Severity is `pass`, `info`, `warning`, or `error`. A `pass` row is written only after a real measurement.

## DSP backends

Python keeps the GUI, CLI, asset library, detection policy, repair planning, and reports. DSP kernels can run on:

- `python`: the V7 NumPy/SciPy reference
- `native`: the C++17 engine loaded through pybind11
- `auto`: native when the extension loads, otherwise Python

If the C++ extension cannot load, AudioQA falls back to Python and reports the active backend. Set the backend with `AUDIOQA_BACKEND`, `audioqa --backend native`, `audioqa backend --set python`, or Studio preferences.

Loudness and true peak follow the published ITU-R BS.1770 / EBU R128 structure only in part. They are **not** certified meters. See [DSP_ALGORITHMS.md](DSP_ALGORITHMS.md).

## Repair rules

- Original files are read-only. Repaired audio is written to a separate output directory.
- A backup copy of each repaired source is stored with the repair output.
- Duplicate files are reported and never deleted.
- Planned operations can be previewed before repair.
- After repair, the written file is measured again.
- Noise reduction is available and is not applied to every file by default.

Do not set the output directory to the source library, or to a folder inside it.

## Requirements

- Python 3.11 or later
- A C++17 compiler and CMake 3.16+ to build the native engine
- `numpy`, `scipy`, `soundfile`, and `PySide6`
- `pybind11` to build the extension
- Optional: FFmpeg for formats that libsndfile cannot decode
- Optional: PyQtGraph is not required; the studio still draws waveform and spectrum with Qt

JUCE is not used. Its GPL/commercial license is a poor fit unless the product is GPL or commercially licensed. Eigen is not required. File decode stays in Python through SoundFile/libsndfile.

On Linux, Qt also needs the usual X11/EGL runtime libraries and fonts with CJK coverage if the Chinese interface is used.

## Install

From the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python scripts/build_native.py
```

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python scripts\build_native.py
```

See [BUILD.md](BUILD.md) for CMake presets, the Windows batch script, and extension loading.

## Run the desktop application

```bash
audioqa-studio
```

or:

```bash
python -m audioqa.studio
```

The studio keeps the V7 industrial layout and adds backend selection, native engine status, a performance panel, before/after metrics, and a benchmark viewer.

## Command line

```bash
audioqa scan ./Assets/Audio
audioqa --backend native scan ./Assets/Audio --profile unity
audioqa validate ./GameAudio --report report.json
audioqa repair ./GameAudio --output ./FixedAudio
audioqa backend
audioqa tools
audioqa benchmark --files 100
```

## Agent and MCP tools

`audioqa tools` prints structured tool definitions. A language model must not edit raw audio. High-risk tools require `confirm=true`, write a copy, and revalidate. DSP still runs when no model is available. This tree has no LM Studio or DeepSeek module to reuse.

## Tests

```bash
python scripts/build_native.py
./native/build/audioqa_native_tests
python -m pytest -q
```

## Documentation

- [Architecture](ARCHITECTURE.md)
- [Build](BUILD.md)
- [DSP algorithms](DSP_ALGORITHMS.md)
- [Benchmarks](BENCHMARKS.md)
- [Changelog](CHANGELOG.md)
- [GUI manual](docs/gui.md)
- [CLI manual](docs/cli.md)
- [Known limits](docs/known-limits.md)

## Known limits

Loudness is approximate, true peak is a 4x oversampling estimate, hum detection is spectral, native resampling is a windowed-sinc interpolator rather than a polyphase reference implementation, loop repair still needs listening, and chunked offline processing is not a real-time engine.
