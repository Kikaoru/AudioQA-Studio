#pragma once

#include "audioqa/audio_buffer.hpp"

namespace audioqa {

AudioBuffer remove_dc(const AudioBuffer& input);
AudioBuffer apply_gain(const AudioBuffer& input, double gain_db, double peak_ceiling = 0.99);
AudioBuffer normalize_peak(const AudioBuffer& input, double target_peak);
AudioBuffer normalize_loudness(const AudioBuffer& input, int sample_rate, double target_lufs, double peak_dbfs = -1.0);
AudioBuffer trim_silence(const AudioBuffer& input, int sample_rate, double threshold = 0.0015);
AudioBuffer fade_in_out(const AudioBuffer& input, int sample_rate, double fade_in_ms, double fade_out_ms);
AudioBuffer crossfade(const AudioBuffer& a, const AudioBuffer& b, int fade_frames);
AudioBuffer convert_channels(const AudioBuffer& input, int target_channels);
AudioBuffer route_channels(const AudioBuffer& input, const int* order, int order_count);
AudioBuffer reduce_noise(const AudioBuffer& input, int sample_rate, double strength);
AudioBuffer fix_loop_seam(const AudioBuffer& input, int sample_rate, double crossfade_ms);

}  // namespace audioqa
