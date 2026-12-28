# AudioQA Studio

AudioQA Studio is a desktop and command-line tool for checking game audio assets, writing repaired copies without modifying the original files, and monitoring a live input or synthetic stream. Version 9 keeps the V8 native offline DSP engine, asset library, detection, repair, CLI, studio, and Agent tools, and adds a real-time monitor path.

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

Live monitoring reports peak, RMS, DC, clipping, crest, stereo balance, phase, noise floor, hum ratios, spectrum, silence, dropout, and loudness windows. A loudness number is shown only after its measurement window is complete.

## DSP backends

Python keeps the GUI, CLI, asset library, detection policy, repair planning, reports, and Agent tools. Offline DSP kernels can run on:

- `python`: the V7 NumPy/SciPy reference
- `native`: the C++17 engine loaded through pybind11
- `auto`: native when the extension loads, otherwise Python

If the C++ extension cannot load, AudioQA falls back to Python and reports the active backend. Set the backend with `AUDIOQA_BACKEND`, `audioqa --backend native`, `audioqa backend --set python`, or Studio preferences.

The real-time path uses the same native library. Device I/O goes through vendored miniaudio. JUCE is not used.

Loudness and true peak follow the published ITU-R BS.1770 / EBU R128 structure only in part. They are **not** certified meters. See [DSP_ALGORITHMS.md](DSP_ALGORITHMS.md) and [REALTIME_ENGINE.md](REALTIME_ENGINE.md).

## Repair rules

- Original files are read-only. Repaired audio is written to a separate output directory.
- A backup copy of each repaired source is stored with the repair output.
- Duplicate files are reported and never deleted.
- Planned operations can be previewed before repair.
- After repair, the written file is measured again.
- Noise reduction is available and is not applied to every file by default.

Do not set the output directory to the source library, or to a folder inside it.

## Real-time monitor

The Real-Time Monitor dock can start a synthetic stream for testing, or a real input when the host enumerates one. Device open failures are shown as returned by the backend. If no real device exists, hardware start fails with that error.

WASAPI loopback is offered only when miniaudio reports loopback support. On this Linux ALSA host, loopback is unavailable.

A system mix cannot separate internal game tracks. Unity, Unreal, FMOD, and Wwise runtime connectors are reserved and are not claimed as connected.

## Requirements

- Python 3.11 or later
- A C++17 compiler and CMake 3.16+ to build the native engine
- `numpy`, `scipy`, `soundfile`, and `PySide6`
- `pybind11` to build the extension
- Optional: FFmpeg for formats that libsndfile cannot decode

On Linux, Qt also needs the usual X11/EGL runtime libraries and fonts with CJK coverage if the Chinese interface is used. Hardware capture needs a real ALSA, Pulse, WASAPI, or Core Audio device.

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

Workspaces include Asset Manager, Offline Analysis, Audio Repair, Real-Time Monitor, DSP Processing Chain, Recording Sessions, Performance Monitor, and Agent Assistant.

## Command line

```bash
audioqa scan ./Assets/Audio
audioqa --backend native scan ./Assets/Audio --profile unity
audioqa validate ./GameAudio --report report.json
audioqa repair ./GameAudio --output ./FixedAudio
audioqa backend
audioqa tools
audioqa devices --probe
audioqa monitor --seconds 1 --rate 48000 --buffer 256
audioqa benchmark --files 100
audioqa benchmark-rt --seconds 1
```

`audioqa monitor --hardware` opens a real device and fails with the backend error when none is present.

## Agent and MCP tools

`audioqa tools` prints structured tool definitions. A language model must not edit raw audio, enter the audio thread, skip validation, or start microphone recording without authorization. High-risk tools require `confirm=true`. DSP still runs when no model is available. This tree has no LM Studio or DeepSeek module to reuse.

## Tests

```bash
python scripts/build_native.py
python scripts/run_cpp_tests.py
python -m pytest -q
```

CI uses deterministic synthetic streams. Hardware tests stay separate and are skipped when no device is enumerated.

## Documentation

- [Architecture](ARCHITECTURE.md)
- [Real-time engine](REALTIME_ENGINE.md)
- [Build](BUILD.md)
- [DSP algorithms](DSP_ALGORITHMS.md)
- [Benchmarks](BENCHMARKS.md)
- [Changelog](CHANGELOG.md)
- [GUI manual](docs/gui.md)
- [CLI manual](docs/cli.md)
- [Known limits](docs/known-limits.md)

## Known limits

Loudness is approximate, true peak is a 4x oversampling estimate offline and a block peak estimate in the live path, hum detection is spectral, native resampling is a windowed-sinc interpolator rather than a polyphase reference implementation, and loop repair still needs listening. Live end-to-end latency was not measured on this machine because no audio device was present. Buffer duration is not end-to-end latency.
