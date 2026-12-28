# CLI manual

Install the package, then use `audioqa`.

V9 commands: `audioqa backend`, `audioqa tools`, `audioqa devices --probe`, `audioqa monitor --seconds 1`, `audioqa benchmark --files 100`, `audioqa benchmark-rt --seconds 1`, and `--backend auto|native|python`.

## Scan

```bash
audioqa scan ./Assets/Audio
audioqa scan ./Assets/Audio --profile unity
audioqa scan ./GameAudio --fail-on error
audioqa scan ./GameAudio --engine unity --output runs/unity
```

`--profile` accepts `general`, `unity`, `unreal`, `fmod`, `wwise`, `mobile`, `pc`, and `custom`.

`--fail-on` exits with code 1 when any finding is at or above `info`, `warning`, or `error`.

Reports are written to the output directory as `report.json`, `report.csv`, and `report.html`.

## Validate

```bash
audioqa validate ./GameAudio --report report.json
```

Validate writes JSON and CSV reports. The default `--fail-on` value is `error`.

## Repair

```bash
audioqa repair ./GameAudio --output ./FixedAudio
```

Repaired audio is written under `./FixedAudio/repaired/`. Originals stay in place. A backup copy is stored under the repair output tree.

## Profiles and loops

```bash
audioqa profile --list
audioqa profile --show unity
audioqa profile --export unity.json --preset unity
audioqa loop ./music/theme.wav --start 0.0 --end 12.0
```

## Engine discovery

```bash
audioqa engine unity ./MyUnityProject
audioqa engine wwise ./MyWwiseProject
```

Unsupported proprietary files are listed with `"supported": false`.

## Devices and monitoring

```bash
audioqa devices --probe
audioqa monitor --seconds 1 --rate 48000 --buffer 256
audioqa monitor --hardware --seconds 1
```

`devices` lists real inputs and outputs. Null devices are omitted. `--probe` tries to open the default device and prints the backend error when the open fails. `monitor` uses a synthetic stream unless `--hardware` is set. Hardware start fails when no real device is enumerated.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Command completed and `--fail-on` was not triggered |
| 1 | `--fail-on` matched one or more findings |
| 2 | Argument or runtime failure from the parser or process |

## CI

See `.github/workflows/audioqa.yml` for a GitHub Actions example that installs the package, runs tests, scans a demo library, and validates with `--fail-on error`.
