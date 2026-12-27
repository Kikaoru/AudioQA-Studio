# Architecture

AudioQA Studio V8 keeps the V7 Python application and adds a native DSP engine. Python remains responsible for the GUI, CLI, asset library, detection policy, repair planning, reports, and job scheduling.

## Layers

| Layer | Location | Role |
| --- | --- | --- |
| Studio / CLI | `src/audioqa/studio`, `src/audioqa/cli.py` | User workflow |
| Jobs and assets | `jobs.py`, `scan.py`, `assets/`, `storage/` | Library scan, SQLite, reports |
| Detection / repair policy | `detect/`, `repair/` | Thresholds, plans, non-destructive writes |
| DSP package | `src/audioqa/dsp/` | Backend selection and V7-compatible exports |
| Python reference | `dsp/legacy.py`, `dsp/python_backend.py` | NumPy/SciPy oracle and fallback |
| Native backend | `dsp/native_backend.py`, `native/` | C++ kernels through pybind11 |
| Agent tools | `src/audioqa/agent/` | Structured tools; no raw-audio edits by a model |

`from audioqa.dsp import peak_rms` still works. The `dsp` package re-exports the active backend.

## Native layout

```
native/
  CMakeLists.txt
  include/audioqa/     AudioBuffer, analysis, FFT, filters, resample, repair, pipeline, streaming
  src/core             pipeline
  src/analysis
  src/transforms
  src/filters
  src/dynamics
  src/resampling
  src/streaming
  src/bindings         pybind11 module `_native`
  tests                C++ assert runner
```

`AudioBuffer` stores interleaved `float64`. Sample rate is validated in the range 1000–384000 Hz. Bindings copy NumPy input into the C++ buffer, release the GIL during the kernel, and convert C++ exceptions to Python exceptions.

## Pipeline

1. Decode with SoundFile or optional FFmpeg
2. Analyze with the active DSP backend
3. Detect issues with the existing policy
4. Plan repairs
5. Run DSP on copies
6. Revalidate the written file
7. Export reports

Original files stay read-only unless a caller confirms an overwrite. The default repair path never overwrites the source.

## Backends

`audioqa.dsp.backend` loads native when requested or when `auto` can import `_native`. If native fails, the process uses Python and records the reason in `backend_status()`.

## Offline, streaming, and real-time

V8 processing is offline. `dsp/chunked.py` and `native` `RingBuffer` / `StreamProcessor` prepare block processing, reusable buffers, and latency measurement for V9.

Chunked offline work is not a real-time system. A future real-time path would need no allocation, no blocking locks, no file I/O, no network, and no GUI on the audio thread. V8 does not process microphone input.

## Dependencies

- JUCE: not used (GPL/commercial)
- Eigen: not used
- libsndfile: used through SoundFile in Python
- FFT: vendored radix-2 implementation, no extra runtime library
- SIMD: scalar C++ in V8; no speedup is claimed without a later measured pass

## Threading

Studio scan and repair still run on a `QThread`. Native kernels release the GIL. Worker counts should stay near the CPU count to avoid oversubscription.
