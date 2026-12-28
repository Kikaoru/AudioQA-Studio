# Test results and known limits

V9 keeps the V8 native offline backend and adds a real-time monitor. Loudness and true peak are still uncertified.

## Tests

Run:

```bash
python scripts/build_native.py
python scripts/run_cpp_tests.py
QT_QPA_PLATFORM=offscreen python -m pytest -q
```

Last full Python run on this tree: **107 passed**. Native C++ tests passed. The suite uses generated signals and a synthetic real-time stream. It does not use recorded game audio.

## Measured real-time results on this machine

Host: Linux 6.12.120+ x86_64, Python 3.12.3, miniaudio ALSA.  
Hardware present: no. Loopback supported: no.  
Hardware start returned `no real audio device is available`.  
Hardware probe returned the same error.

Synthetic 48000 Hz callback timings, 1.0 s runs:

| Buffer | Buffer duration ms | P50 ms | P95 ms | P99 ms | Max ms | Software latency ms | Underruns | Overruns |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 1.333 | 0.0006 | 0.0009 | 0.0025 | 0.0080 | 1.334 | 0 | 0 |
| 128 | 2.667 | 0.0009 | 0.0026 | 0.0035 | 0.0136 | 2.669 | 0 | 0 |
| 256 | 5.333 | 0.0017 | 0.0043 | 0.0061 | 0.0239 | 5.335 | 0 | 0 |
| 512 | 10.667 | 0.0032 | 0.0066 | 0.0068 | 0.0071 | 10.673 | 0 | 0 |

Buffer duration is not end-to-end latency. End-to-end latency was not measured because no device or loopback path exists here.

## Known limits

- Integrated loudness is an approximate value for comparison, not a certified broadcast meter.
- Live loudness uses an RMS-based approximation on the analysis thread.
- True peak offline uses 4x oversampling. The live path currently tracks block peak as true-peak estimate.
- Hum detection reports spectral or Goertzel candidates. Strong low-frequency instruments can also be flagged.
- Loop checks still need listening, especially for dense music.
- MP3 and some compressed formats depend on libsndfile or FFmpeg.
- Proprietary engine packages are reported as unsupported.
- Unity, Unreal, FMOD, and Wwise runtime connectors are reserved and not implemented.
- A system mix cannot separate internal game tracks.
- WASAPI loopback is available only when miniaudio reports loopback support.
- This Linux host had no real audio device, so hardware buffer sweeps were not run.
- Desktop playback depends on the host audio backend.
- Automatic repair cannot restore clipped peaks that were already lost.
