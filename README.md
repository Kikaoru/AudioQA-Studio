# AudioQA Studio

AudioQA Studio checks game audio assets, writes repaired copies without modifying the original files, monitors a live or synthetic stream, and can run an optional measurement-first agent. Version 10 keeps the V6–V9 analysis, native DSP, repair, CLI, studio, and real-time engine.

## What it checks

For readable audio files, AudioQA measures and reports clipping, DC offset, silence, noise floor, peak, RMS, LUFS, true peak, sample rate, bit depth, channels, 50/60 Hz hum, duplicates, corrupt files, loop seams, phase, memory estimate, and naming rules. A `pass` row is written only after a real measurement.

Live monitoring reports peak, RMS, DC, clipping, crest, balance, phase, noise floor, hum ratios, spectrum, silence, dropout, and loudness windows. A loudness number is shown only after its window is complete.

## DSP backends

- `python`: NumPy/SciPy reference
- `native`: C++17 engine through pybind11
- `auto`: native when the extension loads, otherwise Python

DSP, scan, repair, and the studio still run when no language model is available.

## Agent

The agent reads measurements first. It can plan tool calls, wait for approval, write repaired copies, and revalidate. It must not invent measurements, run a shell, or edit raw sample buffers.

Supported model backends: LM Studio, DeepSeek, OpenAI-compatible, and a custom endpoint. Settings include base URL, API key, model, temperature, context, streaming, timeout, and retry. Keys are stored in a user-only local file and are never written to source, logs, git, or the installer.

If a backend is unavailable, the connection test reports the error. Agent benchmarks then omit model scores.

## Repair rules

- Original files are read-only. Repaired audio is written to a separate output directory.
- High-risk agent actions need confirmation.
- After repair, the written file is measured again.

## Real-time monitor

The Real-Time Monitor dock can start a synthetic stream, or a real input when the host enumerates one. Device open failures are shown as returned by the backend. WASAPI loopback is offered only when miniaudio reports support. A system mix cannot separate internal game tracks. Unity, Unreal, FMOD, and Wwise runtime connectors are reserved.

The realtime assistant runs off the audio thread. A model failure does not stop the stream.

## Requirements

- Python 3.11 or later for source installs
- C++17 compiler and CMake 3.16+ to build the native engine
- `numpy`, `scipy`, `soundfile`, and `PySide6`
- Optional: FFmpeg, a local or cloud LLM backend

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python scripts/build_native.py
```

Windows portable and installer packages are described in [RELEASE.md](RELEASE.md). They were not built on the Linux development host.

## Run

```bash
audioqa-studio
audioqa scan ./Assets/Audio
audioqa devices --probe
audioqa monitor --seconds 1
audioqa llm-test
audioqa agent "repair 50 Hz hum" --path ./sfx/hum.wav --output ./agent_out --approve
audioqa benchmark-agent
```

## Tests

```bash
python scripts/build_native.py
python scripts/run_cpp_tests.py
python -m pytest -q
```

## Documentation

- [Architecture](ARCHITECTURE.md)
- [Real-time engine](REALTIME_ENGINE.md)
- [Build](BUILD.md)
- [Release](RELEASE.md)
- [DSP algorithms](DSP_ALGORITHMS.md)
- [Benchmarks](BENCHMARKS.md)
- [Changelog](CHANGELOG.md)
- [Contributing](CONTRIBUTING.md)
- [Security](SECURITY.md)
- [Third-party notices](THIRD_PARTY_NOTICES.md)
- [Known limits](docs/known-limits.md)

## Known limits

Loudness is approximate. Live true peak is a block-peak estimate. This Linux host had no real audio device and no running LLM backend. Windows packages are unverified here. The project license is unchanged and was not selected in this release.
