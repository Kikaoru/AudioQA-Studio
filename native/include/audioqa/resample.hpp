#pragma once

#include "audioqa/audio_buffer.hpp"

#include <string>

namespace audioqa {

enum class ResampleQuality { Fast, Balanced, HighQuality };

ResampleQuality parse_quality(const std::string& name);
AudioBuffer resample(const AudioBuffer& input, int source_rate, int target_rate, ResampleQuality quality);
std::size_t resampled_frames(std::size_t frames, int source_rate, int target_rate);

}  // namespace audioqa
