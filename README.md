# AudioQA Studio

AudioQA Studio is a native desktop application for checking the quality of game audio libraries and writing repaired copies without modifying the original files. It is intended for large asset trees: sound effects, voice, music, and looping ambience.

The same detection and repair core is also available from the command line. Unity, Unreal Engine, Wwise, and FMOD project connectors are reserved as extension points and are not implemented yet.

## What it checks

For WAV, FLAC, OGG, AIFF, and similar files, AudioQA reports:

- Sample rate and bit depth against the project specification
- Clipping and hard distortion
- Background noise and 50/60 Hz mains hum candidates
- Loudness against the target, and spread within a category
- Loop seam continuity
- Byte-identical or decoded-content duplicates
- Channel layout by folder category (for example mono effects, stereo music)
- File size and decoded memory cost
- Excess leading, trailing, or internal silence
- Container format and naming rules

Results appear in the studio tables, the property inspector, and JSON/HTML reports. Each finding is marked repairable or report-only.

## Repair rules

- Original files are read-only. Repaired audio is written to a separate output directory.
- Source hashes are checked after the scan and again before writing.
- Duplicate files are reported and never deleted.
- Declipping can reduce flat-topped distortion; it cannot restore peaks that were already lost.
- After repair, files are measured again so before/after values can be compared.

Do not set the output directory to the source library, or to a folder inside it.

## Requirements

- Python 3.11 or later
- A desktop environment capable of running Qt 6
- `numpy`, `scipy`, `soundfile`, and `PySide6`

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

Typical workflow:

1. Generate a demo library, or open an existing asset directory (`File > Open Library`, `Ctrl+O`).
2. Review or edit the project specification on the Specification tab. Save it if the project needs a custom file.
3. Set an output directory outside the library (`File > Set Output Directory`).
4. Scan (`Scan > Scan Library`, `F5`). Inspect files in the asset table, findings list, library tree, and property inspector.
5. Review the repair plan, include or exclude files, then repair (`Repair > Repair Library`, `F6`).
6. Compare original and repaired audio on the Compare tab. Waveforms and metrics are shown together; playback uses the system audio device when available.
7. Export JSON or HTML reports from the Report menu.

The interface language can be switched between English and Chinese under `Tools > Language`. Dock panels can be moved, resized, tabbed, or closed. Named workspaces store the layout. Specification edits and repair-plan inclusion support undo and redo.

Keyboard shortcuts include `Ctrl+O` open, `Ctrl+S` save specification, `F5` scan, `F6` repair, `Esc` stop the current task, `Ctrl+F` find, `Ctrl+Z` / `Ctrl+Y` undo and redo, and `Space` to play the selected file.

## Command line

Generate a demo library with typical defects and scan it:

```bash
audioqa demo --output data/demo_library
audioqa scan data/demo_library --spec specs/default.json --output runs/scan
```

Scan a real library:

```bash
audioqa scan /path/to/game_audio --spec specs/default.json --output runs/scan --workers 4
```

Scan and repair:

```bash
audioqa repair /path/to/game_audio --spec specs/default.json --output runs/repair
```

Repaired files are written under `runs/repair/repaired/`, using the source library’s relative paths and a `.wav` extension.

Open the HTML report:

```bash
audioqa serve runs/repair
```

Then open `http://127.0.0.1:8765/report.html` or `http://127.0.0.1:8765/compare.html`.

Print the active specification:

```bash
audioqa spec --spec specs/default.json
```

## Project specification

The default specification is `specs/default.json`. Copy it and edit the fields your project needs:

| Field                                  | Meaning                                                  |
| -------------------------------------- | -------------------------------------------------------- |
| `sample_rate` / `allowed_sample_rates` | Target and allowed sample rates                          |
| `bit_depth` / `allowed_bit_depths`     | Target and allowed bit depths                            |
| `allowed_formats`                      | Allowed container formats                                |
| `loudness`                             | Target loudness, tolerance, peak ceiling, library spread |
| `channels.by_folder`                   | Expected channel count by folder category                |
| `silence`                              | Leading, trailing, and internal silence limits           |
| `clipping`                             | Clipped-sample fraction and flat-top thresholds          |
| `noise`                                | Noise floor, SNR, hum detection                          |
| `loops`                                | Loop folders, filename tokens, seam thresholds           |
| `size`                                 | File size, decoded memory, and duration limits           |
| `naming`                               | Filename rules                                           |

Place effects in `sfx/`, music in `music/`, and looping ambience in `ambience/`, or include `loop` in the filename, so category rules can apply.

## Commands

| Command          | Purpose                                              |
| ---------------- | ---------------------------------------------------- |
| `audioqa-studio` | Open the desktop application                         |
| `audioqa scan`   | Scan a library and write reports                     |
| `audioqa repair` | Scan, write repaired files, and write a compare page |
| `audioqa demo`   | Generate a demo audio library                        |
| `audioqa serve`  | Serve the HTML report locally                        |
| `audioqa spec`   | Print the specification JSON                         |

For large libraries, set `--workers` or the studio preference for scan threads. Measurement is per file. Spectrum checks on long files use a leading window to keep batch scans bounded.

## Layout

```
src/audioqa/           Detection, repair, reports, command line
  detect/              Per-file detectors and library roll-up
  repair/              Repair planning and writing
  studio/              PySide6 desktop application
  integrations/        Unity / Unreal / Wwise / FMOD extension points
  data/default_spec.json
specs/default.json     Editable project specification
tests/                 Synthetic-audio tests
```

The integration modules define three operations: discover audio in an engine project, read import settings, and write suggested settings. Calling them currently reports that the connector is not implemented. Scan an exported audio directory until those connectors exist.

## Tests

```bash
python -m pytest -q
```

Tests use generated tones, clipped signals, hum, noise, silence padding, and loop seams. They do not require recorded material.

## Recommended use

1. Edit the specification for the project, then scan the library.
2. Inspect errors first (sample rate, bit depth, channels, unreadable files), then warnings.
3. After repair, listen to the compare view, especially loops, voice, and music.
4. Import repaired files into the engine or middleware only after review.
5. Keep the repair output directory outside the source library.

## Known limits

- Loudness is an approximate integrated value for batch comparison, not a full broadcast loudness meter.
- Hum detection reports spectral candidates; strong low-frequency instruments can also be flagged.
- Broadband effects such as explosions or wind may be marked as background noise and need category context plus listening.
- Loop checks use end-to-start discontinuity and short-window correlation. Complex musical loops still need listening.
- Near-duplicates that were re-encoded, edited, or pitch-shifted may not be grouped.
- Automatic noise reduction is conservative spectral attenuation. Heavily noisy assets may still need to be remade.
- Engine project files and middleware projects are not rewritten.
- Desktop playback depends on the host audio backend. Scanning, repair, and reports still work if playback is unavailable.
