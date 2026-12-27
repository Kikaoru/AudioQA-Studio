# Changelog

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
