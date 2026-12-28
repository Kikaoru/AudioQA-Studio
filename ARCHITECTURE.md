# Architecture

AudioQA Studio V10 keeps the V9 application, native DSP, and real-time monitor, and adds an optional agent. DSP does not depend on a language model. Python remains responsible for the GUI, CLI, asset library, detection policy, repair planning, reports, job scheduling, recording files, alerts, and Agent tools. C++ owns the audio callback, lock-free rings, stateful processing chain, and device I/O.

## Layers

| Layer | Location | Role |
| --- | --- | --- |
| Studio / CLI | `src/audioqa/studio`, `src/audioqa/cli.py` | User workflow |
| Jobs and assets | `jobs.py`, `scan.py`, `assets/`, `storage/` | Library scan, SQLite, reports |
| Detection / repair policy | `detect/`, `repair/` | Thresholds, plans, non-destructive writes |
| DSP package | `src/audioqa/dsp/` | Backend selection and V7-compatible exports |
| Python reference | `dsp/legacy.py`, `dsp/python_backend.py` | NumPy/SciPy oracle and fallback |
| Native backend | `dsp/native_backend.py`, `native/` | C++ kernels through pybind11 |
| Real-time control | `src/audioqa/realtime/` | Device list, monitor session, recording, alerts, game mode |
| Agent tools | `src/audioqa/agent/` | Planner, approval loop, memory, diagnosis |
| LLM backends | `src/audioqa/llm/` | LM Studio, DeepSeek, OpenAI-compatible, custom |

`from audioqa.dsp import peak_rms` still works. The `dsp` package re-exports the active backend.

## Native layout

```
native/
  CMakeLists.txt
  include/audioqa/     AudioBuffer, analysis, FFT, filters, resample, repair, pipeline, streaming, realtime
  src/core             pipeline
  src/analysis
  src/transforms
  src/filters
  src/dynamics
  src/resampling
  src/streaming        offline RingBuffer and lock-free SPSC ring
  src/realtime         miniaudio devices, callback, chain, analysis thread
  src/bindings         pybind11 module `_native`
  third_party/miniaudio
  tests                C++ assert runner
```

`AudioBuffer` stores interleaved `float64`. Sample rate is validated in the range 1000–384000 Hz. Bindings copy NumPy input into the C++ buffer, release the GIL during offline kernels, and convert C++ exceptions to Python exceptions.

## Offline pipeline

1. Decode with SoundFile or optional FFmpeg
2. Analyze with the active DSP backend
3. Detect issues with the existing policy
4. Plan repairs
5. Run DSP on copies
6. Revalidate the written file
7. Export reports

Original files stay read-only unless a caller confirms an overwrite. The default repair path never overwrites the source.

## Real-time path

```
input callback
  -> input gain
  -> native DSP chain
  -> output gain / monitor
  -> lock-free analysis ring
  -> lock-free record ring

background analysis thread -> meters, spectrum, loudness windows
background recording thread -> WAV writer
GUI timer -> snapshot meters and plots
```

Named types: `AudioStream`, `AudioDeviceManager`, `RealTimeProcessor`, `StatefulDSPProcessor`, `LockFreeRingBuffer`, `ProcessingGraph`, `ParameterManager`, `AudioMonitor`, `LatencyTracker`. `RealtimeEngine` owns the stream.

The callback does not allocate heap blocks for the audio path, does not open files, does not call Python or an LLM, and does not update the GUI. Parameter and chain edits are published from the control thread through atomics and a double-buffered graph.

## Backends

`audioqa.dsp.backend` loads native when requested or when `auto` can import `_native`. If native fails, the process uses Python and records the reason in `backend_status()`.

Device I/O uses miniaudio (public domain / MIT-0). Host APIs are WASAPI on Windows, ALSA/Pulse/JACK on Linux, and Core Audio on macOS, as provided by miniaudio. Loopback is reported only when `ma_context_is_loopback_supported` is true. That is WASAPI in this miniaudio version.

## Dependencies

- JUCE: not used (GPL/commercial)
- PortAudio: not added
- Eigen: not used
- miniaudio: vendored header
- libsndfile: used through SoundFile in Python
- FFT: vendored radix-2 implementation, no extra runtime library

## Threading

Studio scan and repair still run on a `QThread`. Native offline kernels release the GIL. The real-time callback runs on the miniaudio thread or the synthetic worker. Analysis, recording, GUI refresh, and LLM calls stay off that thread.
