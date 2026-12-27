# DSP algorithms

This document describes the V8 native kernels. Units are linear amplitude unless noted. Complexity is for `N` frames and `C` channels.

These implementations are engineering measurements. **They are not certified ITU-R BS.1770 or EBU R128 meters.**

## Core types

- `AudioBuffer`: interleaved `float64`, mono or multichannel
- `AudioFormat` / `AudioMetadata` / `ChannelLayout`: rate, channels, sample format, path
- Illegal sample rates outside 1000–384000 Hz raise `invalid_argument`
- NaN or Inf in a buffer created from NumPy is rejected

## Analysis

| Analyzer | Math | Inputs | Outputs / units | Special cases | Complexity | Limits |
| --- | --- | --- | --- | --- | --- | --- |
| Peak | `max(abs(x))` | buffer | linear peak | empty → 0 | O(NC) | sample peak, not true peak |
| RMS | `sqrt(mean(x^2))` | buffer | linear RMS | empty → 0 | O(NC) | all channels pooled |
| DC offset | max channel `abs(mean)` | buffer | linear | empty → 0 | O(NC) | |
| Clipping | fraction `abs(x) >= threshold` | buffer, threshold 0.999 | 0–1 | empty → 0 | O(NC) | |
| Silence | 20 ms frames, RMS of per-sample max abs | buffer, rate, threshold 0.0015 | seconds and fraction | empty → silent | O(NC) | frame grid |
| Zero-crossing rate | mono mix sign changes / (N-1) | buffer | 0–1 | N < 2 → 0 | O(NC) | |
| Crest factor | peak / RMS | buffer | ratio | RMS ~ 0 → 0 | O(NC) | |
| Dynamic range | 95th minus 10th percentile of frame RMS, dB | buffer, rate | dB | short → 0 | O(NC + F log F) | |
| Channel correlation | Pearson correlation of channels 0 and 1 | buffer | -1–1 | mono or N < 8 → 0 | O(N) | |
| Stereo balance | `(rmsR - rmsL) / (rmsR + rmsL)` | buffer | -1–1 | mono → 0 | O(N) | |
| Phase | same as channel correlation | buffer | -1–1 | | O(N) | |
| Spectrum centroid / bandwidth | Hann, rFFT, magnitude-weighted mean and spread | buffer, rate | Hz | N < 64 → 0 | O(N log N) | first power-of-two window up to 4096 |
| Noise floor | 25th percentile of spectrum power in dB, or 10th percentile of frame RMS | buffer, rate | dBFS or dB | | O(N log N) | two related estimators |
| Hum 50/60 Hz | rFFT power near 50/60 Hz over 20–4000 Hz | buffer, rate | ratios and candidate list | N < 64 → none | O(N log N) | single window, not Welch |
| Loop seam | max channel jump and slope change | buffer | jump linear, continuity 0–1 | N < 8 → jump 0, continuity 1 | O(C) | |
| True peak | 4x windowed-sinc oversampling | buffer, oversample | linear | N < 8 → sample peak | O(N C taps oversample) | approximation of BS.1770 Annex 2, not certified |
| Integrated loudness | one-pole 60 Hz high-pass, mean square, `-0.691 + 10 log10(ms)` | buffer, rate | LUFS-like | empty → -240 | O(NC) | not full K-weighting, no BS.1770 gate |
| Short-term loudness | last 3 s of the integrated estimator | buffer, rate | LUFS-like | shorter than 3 s → integrated | O(NC) | not EBU Mode |

Python reference loudness still uses the V7 Butterworth K-weight approximation. Native and Python LUFS values can differ. Neither is a certified meter.

## FFT

- Radix-2 complex FFT/IFFT, power-of-two sizes
- Real FFT returns `N/2+1` bins
- STFT: configurable FFT size, hop, window; magnitude frames
- Inverse STFT reconstructs from magnitude with overlap-add; phase is discarded, so iSTFT is not a perfect inverse of a general signal
- Windows: rectangular, Hann, Hamming, Blackman, Blackman-Harris
- PSD scales by sample rate and window power
- Frequency location and amplitude are checked with a bin-centered sine

## Filters

RBJ biquads: low-pass, high-pass, band-pass, band-stop, notch, peak EQ.

- Cutoff must be in `(0, Nyquist)`
- Q must be positive
- State starts at zero and resets per channel
- Hum notch is 50 or 60 Hz, Q=30, causal (not `filtfilt`)
- Stability is the standard RBJ bilinear design; this tree does not run a separate pole census

## Resampling

Rates used by the product: 8000, 16000, 22050, 44100, 48000, 96000, 192000. Other rates in the legal range are accepted.

- Fast: linear interpolation
- Balanced: 24-tap windowed sinc
- High Quality: 64-tap windowed sinc
- Cutoff is `min(1, target/source)` for anti-aliasing when downsampling
- Output length is `round(frames * target / source)`
- Channels are processed independently with the same time map

This is a windowed-sinc interpolator, not a tabulated polyphase resampler. Alias rejection and distortion must be read from the accuracy tests, not assumed from a reference library.

## Repair

| Operation | Behavior | Limits |
| --- | --- | --- |
| DC removal | subtract channel mean | |
| Gain | dB scale, optional peak ceiling | |
| Peak normalize | scale to target peak | rejects near silence |
| Loudness normalize | gain from the approximate LUFS meter, then peak ceiling | not a certified loudness meter |
| Silence trim | remove leading/trailing quiet frames with 50 ms pad | native edge trim is simpler than V7 internal-gap trim; V7 internal trim stays on the Python path |
| Fade in/out | linear ramps | |
| Crossfade | linear overlap | |
| Stereo to mono / routing | average or remap | |
| Notch / EQ | biquad | |
| Noise reduction | STFT spectral gate from quiet frames | dulls transients, can leave musical noise; not default |
| Loop seam | crossfade tail into head and shorten | needs listening |

## Validation

Accuracy tests use sine, square, chirp, white noise, impulse, DC, clipped, 50/60 Hz hum, inverted stereo, silence, and loop discontinuity. Metrics include absolute error, relative error, MSE, and SNR where the residual is not silence.
