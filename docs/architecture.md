# Architecture

See [ARCHITECTURE.md](../ARCHITECTURE.md) for the V8 native engine. The V7 notes below still describe the Python application modules.

AudioQA Studio V7 reuses the existing `audioqa` package. New work is split into modules instead of replacing the scan and repair core.

## Existing core

| Module | Role |
| --- | --- |
| `audioqa.dsp` | Measurement and repair DSP |
| `audioqa.io` | Discovery, decode, non-destructive write |
| `audioqa.detect` | Per-file detectors and library roll-up |
| `audioqa.repair` | Plan, preview, write repaired copies |
| `audioqa.jobs` / `audioqa.scan` | Shared scan and repair jobs |
| `audioqa.studio` | PySide6 desktop application |
| `audioqa.cli` | Command line |

## V7 modules

| Module | Role |
| --- | --- |
| `audioqa.assets` | Import, classification, search, change detection |
| `audioqa.storage` | SQLite project config, scan history, repair history |
| `audioqa.profiles` | Presets, JSON import/export, conversion to the scan specification |
| `audioqa.detect.checks` | Measured PASS/INFO/WARNING/ERROR rows |
| `audioqa.loop` | Loop seam analysis and export |
| `audioqa.integrations` | Unity, Unreal, Wwise, FMOD discovery |

## Data flow

1. Import files into the asset library and fingerprint size plus modification time.
2. Scan readable audio with the active specification or profile.
3. Unchanged files can reuse the previous `FileResult` when size and `mtime_ns` match.
4. Findings stay issue-oriented for backward compatibility. `FileResult.checks` stores the full measured checklist.
5. Repair writes a new directory, copies originals to `backup/` and `before/`, then re-analyzes the written file.

## Threading

The desktop studio runs scan and repair on a `QThread`. The UI thread only receives progress and finished signals. SQLite is opened with `check_same_thread=False` so the worker can store scan history.

## Engine boundary

Adapters discover files and read sidecar metadata when it is plain text. They do not decode `.uasset`, `.bnk`, `.wem`, `.bank`, or similar packages. Later editor plugins can implement the reserved `editor_plugin_interface()`.
