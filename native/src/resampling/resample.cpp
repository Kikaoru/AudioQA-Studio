#include "audioqa/resample.hpp"

#include <cmath>
#include <stdexcept>
#include <vector>

namespace audioqa {
namespace {
constexpr double kPi = 3.14159265358979323846;

double sinc(double x) {
    if (std::abs(x) < 1e-12) {
        return 1.0;
    }
    return std::sin(kPi * x) / (kPi * x);
}

int taps_for(ResampleQuality quality) {
    switch (quality) {
    case ResampleQuality::Fast:
        return 8;
    case ResampleQuality::Balanced:
        return 24;
    case ResampleQuality::HighQuality:
        return 64;
    }
    return 24;
}
}  // namespace

ResampleQuality parse_quality(const std::string& name) {
    if (name == "fast") return ResampleQuality::Fast;
    if (name == "balanced") return ResampleQuality::Balanced;
    if (name == "high" || name == "high-quality" || name == "hq") return ResampleQuality::HighQuality;
    throw std::invalid_argument("unknown resample quality");
}

std::size_t resampled_frames(std::size_t frames, int source_rate, int target_rate) {
    require_sample_rate(source_rate);
    require_sample_rate(target_rate);
    if (frames == 0) {
        return 0;
    }
    return static_cast<std::size_t>(std::llround(static_cast<double>(frames) * target_rate / source_rate));
}

AudioBuffer resample(const AudioBuffer& input, int source_rate, int target_rate, ResampleQuality quality) {
    require_sample_rate(source_rate);
    require_sample_rate(target_rate);
    if (source_rate == target_rate) {
        return input;
    }
    const std::size_t out_frames = resampled_frames(input.frames(), source_rate, target_rate);
    AudioBuffer out(input.channels(), out_frames);
    if (input.frames() == 0 || out_frames == 0) {
        return out;
    }
    const double ratio = static_cast<double>(source_rate) / target_rate;
    const int taps = taps_for(quality);
    const double cutoff = std::min(1.0, static_cast<double>(target_rate) / source_rate);
    for (std::size_t n = 0; n < out_frames; ++n) {
        const double src = n * ratio;
        const int center = static_cast<int>(std::floor(src));
        for (int ch = 0; ch < input.channels(); ++ch) {
            if (quality == ResampleQuality::Fast) {
                const std::size_t i0 = std::min<std::size_t>(input.frames() - 1, static_cast<std::size_t>(std::max(0, center)));
                const std::size_t i1 = std::min(input.frames() - 1, i0 + 1);
                const double frac = src - std::floor(src);
                out.at(n, ch) = input.at(i0, ch) * (1.0 - frac) + input.at(i1, ch) * frac;
                continue;
            }
            double acc = 0;
            double norm = 0;
            for (int k = -taps; k <= taps; ++k) {
                const int idx = center + k;
                if (idx < 0 || idx >= static_cast<int>(input.frames())) {
                    continue;
                }
                const double x = src - idx;
                const double window = 0.5 + 0.5 * std::cos(kPi * x / taps);
                const double h = cutoff * sinc(cutoff * x) * window;
                acc += input.at(static_cast<std::size_t>(idx), ch) * h;
                norm += h;
            }
            out.at(n, ch) = std::abs(norm) > 1e-12 ? acc / norm : 0.0;
        }
    }
    return out;
}

}  // namespace audioqa
