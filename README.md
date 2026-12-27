# AudioQA Studio

AudioQA Studio is a desktop and command-line tool for checking game audio assets and writing repaired copies without modifying the original files. Version 7 keeps the existing scan, repair, and studio workflow and adds an asset library, audio profiles, loop analysis, engine discovery, and CI-oriented reports.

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

## Repair rules

- Original files are read-only. Repaired audio is written to a separate output directory.
- A backup copy of each repaired source is stored with the repair output.
- Duplicate files are reported and never deleted.
- Planned operations can be previewed before repair.
- After repair, the written file is measured again.

Do not set the output directory to the source library, or to a folder inside it.

## Requirements

- Python 3.11 or later
- A desktop environment capable of running Qt 6 for the studio
- `numpy`, `scipy`, `soundfile`, and `PySide6`
- Optional: FFmpeg for formats that libsndfile cannot decode

On Linux, Qt also needs the usual X11/EGL runtime libraries and fonts with CJK coverage if the Chinese interface is used.

## Install

From the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

## Run the desktop application

```bash
audioqa-studio
```

or:

```bash
python -m audioqa.studio
```

See [docs/gui.md](docs/gui.md) for the studio layout and workflow.

## Command line

```bash
audioqa scan ./Assets/Audio
audioqa scan ./Assets/Audio --profile unity
audioqa validate ./GameAudio --report report.json
audioqa scan ./GameAudio --fail-on error
audioqa repair ./GameAudio --output ./FixedAudio
```

See [docs/cli.md](docs/cli.md) for reports, exit codes, profiles, and engine discovery.

## Profiles

Presets:

- General Game Audio
- Unity
- Unreal Engine
- FMOD
- Wwise
- Mobile Games
- PC Games
- Custom Profile

Recommended settings are stored separately from engine requirements. A general loudness or sample-rate suggestion is not described as an official engine hard requirement.

```bash
audioqa profile --list
audioqa profile --export unity.json --preset unity
```

## Engine discovery

Phase 1 can scan Unity `Assets` audio, Unreal project and external source audio, Wwise Originals, and FMOD Studio audio assets. Proprietary packages that cannot be decoded are marked unsupported.

See [docs/engines.md](docs/engines.md).

## Layout

```
src/audioqa/           Detection, repair, reports, command line
  assets/              Library import, classification, change detection
  detect/              Per-file detectors, checks, and library roll-up
  repair/              Repair planning and writing
  loop/                Loop seam analysis
  profiles/            Audio profile manager
  storage/             SQLite project store
  studio/              PySide6 desktop application
  integrations/        Unity / Unreal / Wwise / FMOD adapters
  data/default_spec.json
specs/default.json     Editable project specification
docs/                  Architecture, GUI, CLI, engine notes
tests/                 Synthetic-audio tests
packaging/             Windows PyInstaller spec
```

## Tests

```bash
python -m pytest -q
```

Tests use generated tones, noise, hum, clipped signals, DC offset, silence, inverted phase, loop seams, corrupt files, and duplicates.

## Packaging

Windows executable configuration:

```bash
pyinstaller packaging/audioqa-studio.spec
```

Install PyInstaller with `python -m pip install -e ".[packaging]"`.

## Documentation

- [Architecture](docs/architecture.md)
- [GUI manual](docs/gui.md)
- [CLI manual](docs/cli.md)
- [Engine integration](docs/engines.md)
- [Known limits](docs/known-limits.md)
- [Changelog](CHANGELOG.md)

## Known limits

See [docs/known-limits.md](docs/known-limits.md). Loudness is approximate, hum detection is spectral, loop repair still needs listening, and engine write-back APIs are reserved for a later phase.
