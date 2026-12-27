"""Python reference DSP backend. Wraps the V7 algorithms in ``legacy``."""
from __future__ import annotations

from audioqa.dsp import legacy as _legacy

NAME = "python"
NATIVE_AVAILABLE = False
LOAD_ERROR = ""

# Re-export the V7 public surface so callers keep the same names.
sha256_file = _legacy.sha256_file
pcm_sha256 = _legacy.pcm_sha256
ensure_2d = _legacy.ensure_2d
peak_rms = _legacy.peak_rms
dbfs = _legacy.dbfs
clipped_fraction = _legacy.clipped_fraction
flat_top_fraction = _legacy.flat_top_fraction
frame_rms = _legacy.frame_rms
edge_silence = _legacy.edge_silence
noise_floor_and_snr = _legacy.noise_floor_and_snr
hum_candidates = _legacy.hum_candidates
k_weight_approx = _legacy.k_weight_approx
integrated_loudness_lufs = _legacy.integrated_loudness_lufs
spectral_floor_db = _legacy.spectral_floor_db
spectral_flatness = _legacy.spectral_flatness
loop_seam_metrics = _legacy.loop_seam_metrics
dc_offset = _legacy.dc_offset
remove_dc = _legacy.remove_dc
true_peak = _legacy.true_peak
phase_correlation = _legacy.phase_correlation
fade_in_out = _legacy.fade_in_out
spectrum_magnitude = _legacy.spectrum_magnitude
channel_rms = _legacy.channel_rms
resample = _legacy.resample
apply_gain = _legacy.apply_gain
normalize_peak = _legacy.normalize_peak
normalize_loudness = _legacy.normalize_loudness
notch_hum = _legacy.notch_hum
reduce_noise = _legacy.reduce_noise
trim_silence = _legacy.trim_silence
soften_clipped = _legacy.soften_clipped
convert_channels = _legacy.convert_channels
fix_loop_seam = _legacy.fix_loop_seam
bit_depth_of = _legacy.bit_depth_of
subtype_for_bit_depth = _legacy.subtype_for_bit_depth

SILENCE_FRAME_S = _legacy.SILENCE_FRAME_S
SILENCE_RMS = _legacy.SILENCE_RMS
CLIP_LEVEL = _legacy.CLIP_LEVEL
