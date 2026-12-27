# Engine integration notes

Phase 1 discovers source audio and validates it against the active profile. It does not rewrite engine projects.

## Unity

Looks under `Assets/` and skips `Library/`. Reads a sibling `.meta` file when present and reports `forceToMono` if that flag is set. Common source formats such as WAV, MP3, OGG, and AIFF can be measured when the decoder supports them.

## Unreal Engine

Looks under `Content/`, `SourceAudio/`, `Audio/`, or `Source/`. External WAV, FLAC, and OGG files are measured. `.uasset` packages are marked unsupported.

## Wwise

Looks under `Originals/`. Original WAV files are measured. `.wem`, `.bnk`, and `.pck` are marked unsupported.

## FMOD Studio

Looks under the project `Assets/` folder when `Metadata/` is also present. `.bank`, `.fsb`, and `.fev` are marked unsupported.

## Reserved adapters

Each integration exposes `editor_plugin_interface()` with status `reserved` for:

- Unity Editor plugin
- Unreal plugin
- WAAPI
- FMOD Studio API

`apply_import_settings()` currently raises `NotImplementedError` and does not modify source audio.

## Reports

Use the same JSON and CSV reports as a directory scan:

```bash
audioqa scan ./MyUnityProject --engine unity --profile unity --output runs/unity
```
