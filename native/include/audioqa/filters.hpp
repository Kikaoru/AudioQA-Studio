#pragma once

#include "audioqa/audio_buffer.hpp"

#include <string>

namespace audioqa {

enum class FilterType { LowPass, HighPass, BandPass, BandStop, Notch, Peak };

struct Biquad {
    double b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0;
    double z1 = 0, z2 = 0;
    double process(double x);
    void reset();
};

Biquad design_filter(FilterType type, int sample_rate, double freq, double q = 0.707, double gain_db = 0.0);
AudioBuffer apply_biquad(const AudioBuffer& input, Biquad filter);
AudioBuffer notch_hum(const AudioBuffer& input, int sample_rate, double hz);
AudioBuffer parametric_eq(const AudioBuffer& input, int sample_rate, double freq, double q, double gain_db);
FilterType parse_filter(const std::string& name);

}  // namespace audioqa
