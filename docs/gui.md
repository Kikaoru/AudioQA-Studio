# GUI manual

Start the desktop application:

```bash
audioqa-studio
```

or:

```bash
python -m audioqa.studio
```

## Layout

- Top: menu and compact toolbar for project, scan, repair, and playback.
- Left: library tree and asset-type categories.
- Center: asset table with name, format, sample rate, bit depth, channels, duration, loudness, peak, and status. Columns can be moved. Click a header to sort.
- Right: inspector, findings, and audio profile.
- Bottom: waveform, spectrum, transport with playback progress, loop analyzer, real-time monitor, processing chain, recording sessions, and task log.

## Real-time monitor

The Real-Time Monitor dock lists synthetic or real devices, sample rate, and buffer size. Start, pause, stop, probe, record, and game-monitor controls sit on the top row. The left side edits the live chain. The center draws the latest waveform, spectrum, waterfall, and vectorscope from engine snapshots. The right side shows input/output meters and the event log. GUI refresh runs on a timer and does not enter the audio callback.

If the host enumerates no real device, the device list says so and hardware start prints the backend error.

## Typical workflow

1. `File > Open Library` or `File > Import File`.
2. Choose a profile on the Audio Profile dock, or edit the Specification tab.
3. Set an output directory outside the source library.
4. Scan with `F5`, or run `Scan > Incremental Scan` after files change.
5. Filter by category, search, or status.
6. Select a file to inspect measurements, play it, and review loop bounds for looping material.
7. Open the repair plan, preview planned operations, then repair with `F6`.
8. Compare original and repaired audio. Originals are not overwritten.

## Classification

The library suggests BGM, SFX, Dialogue, Ambience, Foley, UI, or Cinematic from folder and file names. Select files and apply a type from the Categories dock to override the suggestion.

## Themes and language

`Tools > Theme` switches light and dark palettes. `Tools > Language` switches English and Chinese.

## Playback

Select a file and press Space, or use the transport bar. If the host has no audio backend, scanning and repair still work.
