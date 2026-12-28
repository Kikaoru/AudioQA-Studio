# AudioQA Studio benchmarks

These numbers were measured on the machine that generated this file. They are not estimates.

- Machine: Linux 6.12.120+ x86_64 | Python 3.12.3 | CPU count 4 | processor x86_64
- Native backend available: True
- Warmup: 1 untimed call; repeats: 5
- Signal: 1.0 s stereo 440 Hz tone at 48 kHz unless noted
- Process RSS before/after batch: 103944 / 318228 KiB

## Kernel timings

| Kernel | Python total s | Python avg s | Python P50 s | Python P95 s | Native total s | Native avg s | Native P50 s | Native P95 s | Speedup |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| peak_rms | 0.000500 | 0.000100 | 0.000092 | 0.000129 | 0.001194 | 0.000239 | 0.000236 | 0.000249 | 0.42 |
| fft_rfft_magnitude | 0.001985 | 0.000397 | 0.000394 | 0.000416 | 0.010896 | 0.002179 | 0.002140 | 0.002320 | 0.18 |
| stft_magnitude | 0.009676 | 0.001935 | 0.001931 | 0.001962 | 0.025535 | 0.005107 | 0.005100 | 0.005136 | 0.38 |
| hum_candidates | 0.028567 | 0.005713 | 0.005737 | 0.005846 | 0.005737 | 0.001147 | 0.001144 | 0.001162 | 4.98 |
| notch_hum | 0.002944 | 0.000589 | 0.000577 | 0.000631 | 0.001742 | 0.000348 | 0.000345 | 0.000361 | 1.69 |
| resample_48k_to_44k | 0.008383 | 0.001677 | 0.001665 | 0.001746 | 0.415457 | 0.083091 | 0.082410 | 0.085708 | 0.02 |

- Peak/RMS absolute error, Python vs native, on the 1 s stereo tone: 6.161737786669619e-15

## Batch analysis

Disk time and DSP time are reported separately. Each file is a 0.05 s WAV.

| Files | Disk write s | Decode s | Python DSP s | Native DSP s | Python files/s | Native files/s |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 0.007440 | 0.000673 | 0.000181 | 0.000121 | 55148.98 | 82894.68 |
| 100 | 0.021234 | 0.007259 | 0.001421 | 0.001180 | 70380.46 | 84750.79 |
| 1000 | 0.222415 | 0.054614 | 0.009910 | 0.010033 | 100907.51 | 99668.63 |
| 10000 | 1.860244 | 0.547415 | 0.104559 | 0.103443 | 95639.37 | 96671.36 |

## Limits

- One machine and one process. Do not treat these numbers as cross-platform performance.
- Native loudness and true peak are approximations, not certified meters.
- Batch files are short generated WAV files, not a production library.

# Real-time engine measurements

These numbers were measured on the machine that generated this section. They are not estimates.

- Machine: Linux-6.12.120+-x86_64-with-glibc2.39 | Python 3.12.3 | CPU count 4
- Backend: miniaudio | host API: ALSA
- Hardware present: False
- Loopback supported: False

Buffer duration is `buffer_frames / sample_rate`. It is not end-to-end latency.
Software latency here is the engine buffer duration plus measured callback time.
Measured end-to-end latency requires a loopback cable or hardware round trip and is not reported on this machine.

No real audio device was enumerated. Hardware callback, underrun, and end-to-end numbers are omitted.
Hardware probe: no real audio device is available

## Synthetic stream, 48000 Hz

| Buffer | Buffer duration ms | Callback P50 ms | Callback P95 ms | Callback P99 ms | Callback max ms | DSP ms | Software latency ms | CPU RSS KiB | Underruns | Overruns | Dropped frames | Callbacks |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 1.333 | 0.0006 | 0.0009 | 0.0025 | 0.0080 | 0.0004 | 1.334 | 104848 | 0 | 0 | 0 | 718 |
| 128 | 2.667 | 0.0009 | 0.0026 | 0.0035 | 0.0136 | 0.0025 | 2.669 | 106048 | 0 | 0 | 0 | 368 |
| 256 | 5.333 | 0.0017 | 0.0043 | 0.0061 | 0.0239 | 0.0017 | 5.335 | 105044 | 0 | 0 | 0 | 186 |
| 512 | 10.667 | 0.0032 | 0.0066 | 0.0068 | 0.0071 | 0.0060 | 10.673 | 106056 | 0 | 0 | 0 | 94 |

## Limits

- Synthetic timings measure the processing callback, not a hardware round trip.
- Hardware buffer sweeps run only when a real device opens at that size.
- Loudness meters are uncertified approximations.
