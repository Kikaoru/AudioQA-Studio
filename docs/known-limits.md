# Test results and known limits

V8 adds a native C++ backend. Loudness and true peak are still uncertified. Native resampling is a windowed-sinc interpolator. Chunked offline processing is not real-time.

## Tests

Run:

```bash
python -m pytest -q
```

The suite uses generated sine waves, noise, hum, clipped signals, DC offset, silence, inverted phase, loop seams, corrupt files, and duplicates. It does not use recorded game audio.

A bulk scan test writes 1000 short generated WAV files and records the elapsed time from that run. Treat that number as a measurement from the current machine, not a product guarantee.

## Known limits

- Integrated loudness is an approximate K-weighted value for batch comparison, not a certified broadcast meter.
- True peak uses 4x oversampling. On files longer than 90 seconds at 48 kHz, the true-peak window is limited to the leading audio to keep batch scans bounded.
- Hum detection reports spectral candidates. Strong low-frequency instruments can also be flagged.
- Broadband effects may be marked as background noise.
- Loop checks still need listening, especially for dense music.
- Near-duplicates that were re-encoded or edited may not group.
- MP3 and some compressed formats depend on libsndfile or FFmpeg.
- Proprietary engine packages are reported as unsupported. The tool does not invent measurements for them.
- Unity, Unreal, WAAPI, and FMOD Studio write-back APIs are reserved and not implemented.
- Desktop playback depends on the host audio backend.
- Automatic repair cannot restore clipped peaks that were already lost.
