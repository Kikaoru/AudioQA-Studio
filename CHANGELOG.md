# Changelog

## 10.0.0

AudioQA Studio V10 keeps V6–V9 analysis, repair, native DSP, and real-time monitoring, and adds an optional measurement-first agent.

### Added

- LLM backends for LM Studio, DeepSeek, OpenAI-compatible, and custom endpoints, with local key storage, connection test, streaming, timeout, retry, and token usage when the backend returns it.
- Agent loop: intent, plan, preview, tool selection, approval, DSP, verification, limited retry, cancel, and resume.
- Expanded tool registry with path checks, preview, and batch repair. Shell and unrestricted filesystem tools are rejected.
- Diagnosis that reads real measurements first and keeps model text separate from verified results.
- Agent workspace with plan, timeline, findings, logs, memory, and model settings.
- Agent benchmark that runs real tools and omits model scores when no backend is available.
- Windows packaging scripts, Inno Setup installer script, and a draft-only release workflow.

### Compatibility

- DSP, scan, repair, CLI, and studio still run when no model is available.
- Original audio is still never overwritten by default.
- Windows portable zip and setup.exe were not built on this Linux host.

## 9.0.0

AudioQA Studio V9 keeps the V8 native offline engine, studio, CLI, detection, repair, and Agent tools, and adds real-time monitoring.

### Added

- miniaudio device enumeration, probe, saved stream config, and honest hardware-open errors.
- Real-time engine with synthetic CI streams, lock-free analysis/record rings, double-buffered processing chain, and a background analysis thread.
- Live meters with incomplete-window state. Loudness values stay hidden until the window is ready.
- Stateful live effects: gain, DC blocker, filters, EQ, gate, compressor, limiter, balance, width, mixer, 50/60 Hz hum removal.
- Alerts with duration and debounce, background WAV recording, session export, and game-monitor mode.
- Studio docks for Real-Time Monitor, DSP Processing Chain, Recording Sessions, and Agent Assistant.
- Agent tools for devices, stream status, live metrics, chain control, recording, and session reports.
- Real-time synthetic benchmarks, CLI `devices` / `monitor` / `benchmark-rt`, and extracted CI helper scripts.

### Compatibility

- V8 offline analysis, repair, GUI docks, and tests remain.
- Original audio is still never overwritten by default.
- Live and offline loudness remain uncertified approximations.
- No Unity, Unreal, FMOD, or Wwise runtime connection is claimed.

## 8.0.0

AudioQA Studio V8 adds a native C++ DSP engine and keeps the V7 studio, CLI, asset library, detection, repair, and reports.

### Added

- C++17 DSP core: `AudioBuffer`, analysis, FFT/STFT, biquad filters, resampling, repair, pipeline, and a ring buffer for later streaming work.
- pybind11 module with NumPy input/output, GIL release on long kernels, and C++ exceptions mapped to Python.
- Unified backend manager: `auto`, `native`, and `python`. If the extension cannot load, the process falls back to Python and reports the active backend.
- Chunked offline helpers, cancel/progress pipeline, and structured Agent/MCP tools.
- Studio panels for backend selection, performance, before/after metrics, and the benchmark file.
- CLI commands `backend`, `tools`, and `benchmark`, plus `--backend`.
- Accuracy tests, C++ tests, CMake build, Windows build script, GitHub Actions native build, `.gitignore`, and pre-commit checks.

### Compatibility

- `from audioqa.dsp import ...` still works.
- Original audio is still never overwritten by default.
- Loudness and true peak remain uncertified approximations.

## 7.0.0

AudioQA Studio V7 keeps the existing detection, repair, CLI, and desktop studio, and adds a project-oriented asset workflow.

### Added

- Asset library import for a single file or a recursive directory, including WAV, FLAC, OGG, AIFF, MP3, and similar formats supported by libsndfile or optional FFmpeg.
- Search, sort, filter, and asset types: BGM, SFX, Dialogue, Ambience, Foley, UI, Cinematic.
- Folder and filename classification suggestions, plus manual classification.
- Change detection, incremental scan cache, SQLite project store, and saved scan history.
- Detector check rows with metric, measured value, threshold, severity, location, and suggested repair. PASS is emitted only after a real measurement.
- DC offset, true peak, RMS, peak, phase correlation, decoded memory estimate, and unsupported engine-format checks.
- Audio Profile Manager with General Game Audio, Unity, Unreal Engine, FMOD, Wwise, Mobile Games, PC Games, and Custom Profile. Recommended settings are stored separately from engine requirements. JSON import and export.
- Loop analyzer: manual bounds, seam jump, slope change, spectrum difference, zero-crossing search, recommended bounds, crossfade repair, and export.
- Batch repair additions: DC removal, peak normalize, fade in/out, original backup, preview plan, per-file error log, and re-analysis of repaired files.
- CLI: `--profile`, `validate`, `--fail-on`, `--report`, `--csv`, `profile`, `loop`, and `engine`.
- Engine adapters that discover Unity Assets audio, Unreal project/source audio, Wwise Originals, and FMOD Studio assets. Proprietary packages are marked unsupported.
- Desktop docks for categories, profile, waveform/spectrum/transport, and loop analysis. Light and dark themes. Movable table columns.
- JSON and CSV reports, GitHub Actions example, and Windows PyInstaller spec.

### Compatibility

- Existing `audioqa scan`, `audioqa repair`, `audioqa demo`, `audioqa serve`, and `audioqa spec` commands remain available.
- Original audio is still never overwritten by default. Repair writes a separate output directory and a backup copy.

## 1.0.0

- Desktop studio, batch scan, specification checks, non-destructive repair, and HTML/JSON reports.
