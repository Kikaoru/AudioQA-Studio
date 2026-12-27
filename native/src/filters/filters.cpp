#include "audioqa/filters.hpp"

#include <cmath>
#include <stdexcept>

namespace audioqa {
namespace {
constexpr double kPi = 3.14159265358979323846;
}

double Biquad::process(double x) {
    const double y = b0 * x + z1;
    z1 = b1 * x - a1 * y + z2;
    z2 = b2 * x - a2 * y;
    return y;
}

void Biquad::reset() {
    z1 = 0;
    z2 = 0;
}

FilterType parse_filter(const std::string& name) {
    if (name == "lowpass" || name == "low-pass") return FilterType::LowPass;
    if (name == "highpass" || name == "high-pass") return FilterType::HighPass;
    if (name == "bandpass" || name == "band-pass") return FilterType::BandPass;
    if (name == "bandstop" || name == "band-stop") return FilterType::BandStop;
    if (name == "notch") return FilterType::Notch;
    if (name == "peak" || name == "eq") return FilterType::Peak;
    throw std::invalid_argument("unknown filter type");
}

Biquad design_filter(FilterType type, int sample_rate, double freq, double q, double gain_db) {
    require_sample_rate(sample_rate);
    if (!(freq > 0.0) || freq >= sample_rate / 2.0) {
        throw std::invalid_argument("illegal cutoff frequency");
    }
    if (!(q > 0.0)) {
        throw std::invalid_argument("Q must be positive");
    }
    const double w0 = 2.0 * kPi * freq / sample_rate;
    const double cosw = std::cos(w0);
    const double sinw = std::sin(w0);
    const double alpha = sinw / (2.0 * q);
    const double A = std::pow(10.0, gain_db / 40.0);
    double b0 = 1, b1 = 0, b2 = 0, a0 = 1, a1 = 0, a2 = 0;
    switch (type) {
    case FilterType::LowPass:
        b0 = (1 - cosw) / 2;
        b1 = 1 - cosw;
        b2 = (1 - cosw) / 2;
        a0 = 1 + alpha;
        a1 = -2 * cosw;
        a2 = 1 - alpha;
        break;
    case FilterType::HighPass:
        b0 = (1 + cosw) / 2;
        b1 = -(1 + cosw);
        b2 = (1 + cosw) / 2;
        a0 = 1 + alpha;
        a1 = -2 * cosw;
        a2 = 1 - alpha;
        break;
    case FilterType::BandPass:
        b0 = alpha;
        b1 = 0;
        b2 = -alpha;
        a0 = 1 + alpha;
        a1 = -2 * cosw;
        a2 = 1 - alpha;
        break;
    case FilterType::BandStop:
    case FilterType::Notch:
        b0 = 1;
        b1 = -2 * cosw;
        b2 = 1;
        a0 = 1 + alpha;
        a1 = -2 * cosw;
        a2 = 1 - alpha;
        break;
    case FilterType::Peak:
        b0 = 1 + alpha * A;
        b1 = -2 * cosw;
        b2 = 1 - alpha * A;
        a0 = 1 + alpha / A;
        a1 = -2 * cosw;
        a2 = 1 - alpha / A;
        break;
    }
    Biquad filter;
    filter.b0 = b0 / a0;
    filter.b1 = b1 / a0;
    filter.b2 = b2 / a0;
    filter.a1 = a1 / a0;
    filter.a2 = a2 / a0;
    return filter;
}

AudioBuffer apply_biquad(const AudioBuffer& input, Biquad filter) {
    AudioBuffer out(input.channels(), input.frames());
    for (int ch = 0; ch < input.channels(); ++ch) {
        filter.reset();
        for (std::size_t i = 0; i < input.frames(); ++i) {
            out.at(i, ch) = filter.process(input.at(i, ch));
        }
    }
    return out;
}

AudioBuffer notch_hum(const AudioBuffer& input, int sample_rate, double hz) {
    if (std::abs(hz - 50.0) > 0.1 && std::abs(hz - 60.0) > 0.1) {
        throw std::invalid_argument("hum notch supports 50 or 60 Hz");
    }
    return apply_biquad(input, design_filter(FilterType::Notch, sample_rate, hz, 30.0));
}

AudioBuffer parametric_eq(const AudioBuffer& input, int sample_rate, double freq, double q, double gain_db) {
    return apply_biquad(input, design_filter(FilterType::Peak, sample_rate, freq, q, gain_db));
}

}  // namespace audioqa
