# Real-time engine

## Backend

AudioQA V9 uses vendored miniaudio 0.11 for device enumeration and I/O. One backend is used. PortAudio, JUCE, and separate WASAPI/ALSA/Core Audio engines were not added.

| Backend | License | V9 decision |
| --- | --- | --- |
| miniaudio | Public domain or MIT-0 | Selected |
| PortAudio | MIT | Not added; would still need a host API |
| JUCE | GPL / commercial | Not added |
| Raw WASAPI / ALSA / Core Audio | OS APIs | Used only through miniaudio |

Loopback is available only when miniaudio reports support. In this miniaudio version that is WASAPI. ALSA, PulseAudio, JACK, and Core Audio report loopback as unsupported.

## Device manager

`audioqa devices` and the monitor dock enumerate real devices and omit null or discard devices such as “Discard all samples”. Each entry includes name, id, host API, default flag, channel count, and candidate sample rates.

Allowed rates: 44100, 48000, 96000.  
Allowed buffers: 64, 128, 256, 512, 1024, and only after a probe reports that the open succeeded.

If no real device exists, enumeration returns an empty list and hardware start returns `no real audio device is available`. Probe returns the same class of error. The last successful stream config is saved to `~/.audioqa/device_config.json`.

## Stream control

Start, pause, resume, and stop are available for synthetic and hardware streams. Synthetic streams are the CI path. Hardware streams require a real enumerated device.

The engine supports mono and stereo, input gain, output gain, monitoring mute, chain bypass, and before/after (dry) monitoring.

## Callback rules

The audio callback:

- copies the input block into preallocated buffers
- runs the live processing graph
- writes analysis and record rings
- updates atomic peak/RMS/DC meters
- stores the latest block in a double buffer

It does not allocate the audio working set, open files, call Python, call an LLM, or refresh the GUI. Long loudness integration, hum ratios, and spectrum run on the analysis thread. Recording writes WAV on a background thread. A disk error sets `record_error` and does not stop the stream.

## Processing chain

Supported live processors:

- input/output gain
- DC blocker
- high-pass, low-pass, band-pass, notch
- parametric EQ
- noise gate, compressor, limiter
- stereo balance, stereo width, channel mixer
- 50 Hz and 60 Hz hum removal

Each processor keeps state across buffers and smooths parameter changes. Algorithm latency is reported as 0 samples for these IIR and gain processors; group delay is frequency-dependent and is not labeled as a fixed sample delay. Chain edits swap a prepared graph so a running callback keeps reading a complete slot list.

## Live analysis

Block meters: peak, RMS, DC, clipping, crest, stereo balance, phase, noise floor, silence, dropout.  
Background meters: spectrum, 50/60 Hz hum ratios, momentary loudness after 0.4 s, short-term loudness after 3.0 s, integrated loudness after 1.0 s.  
Until a window is ready, the GUI shows `collecting` and omits the unfinished loudness value.

Live loudness is an uncertified RMS-based approximation, not a broadcast meter.

## Alerts and recording

Alerts cover clipping, silence, low/high level, hum, noise floor, phase, dropout, underrun, latency, and device error. Each rule has a duration and debounce so one spike does not create an alert storm. Events carry severity, timestamp, and recovery.

Recording can capture the processed stream to WAV, pause and resume, estimate duration and size, and export a session JSON plus alert log.

## Game monitoring

Game mode accepts a synthetic stream, an authorized input, loopback when the host API supports it, or an external stream started by the caller. A system mix cannot separate internal game tracks. Unity, Unreal, FMOD, and Wwise runtime connectors remain reserved and report `connected: false`.

## Limits on this machine

This development host enumerated miniaudio ALSA with no real capture or playback device. Hardware latency, underrun, and loopback were not measured. Synthetic callback timings are in [BENCHMARKS.md](BENCHMARKS.md).
