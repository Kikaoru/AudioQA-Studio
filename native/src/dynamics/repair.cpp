#include "audioqa/repair.hpp"
#include "audioqa/analysis.hpp"
#include "audioqa/fft.hpp"

#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace audioqa {

AudioBuffer remove_dc(const AudioBuffer& input) {
    AudioBuffer out = input;
    if (input.frames() == 0) {
        return out;
    }
    for (int ch = 0; ch < input.channels(); ++ch) {
        double sum = 0;
        for (std::size_t i = 0; i < input.frames(); ++i) {
            sum += input.at(i, ch);
        }
        const double mean = sum / static_cast<double>(input.frames());
        for (std::size_t i = 0; i < input.frames(); ++i) {
            out.at(i, ch) = input.at(i, ch) - mean;
        }
    }
    return out;
}

AudioBuffer apply_gain(const AudioBuffer& input, double gain_db, double peak_ceiling) {
    AudioBuffer out = input;
    const double gain = std::pow(10.0, gain_db / 20.0);
    for (double& sample : out.storage()) {
        sample *= gain;
    }
    const double peak = peak_rms(out).peak;
    if (peak > peak_ceiling && peak > 0) {
        const double scale = peak_ceiling / peak;
        for (double& sample : out.storage()) {
            sample *= scale;
        }
    }
    return out;
}

AudioBuffer normalize_peak(const AudioBuffer& input, double target_peak) {
    const double peak = peak_rms(input).peak;
    if (peak < 1e-6) {
        throw std::invalid_argument("cannot peak-normalize near silence");
    }
    AudioBuffer out = input;
    const double scale = target_peak / peak;
    for (double& sample : out.storage()) {
        sample *= scale;
    }
    return out;
}

AudioBuffer normalize_loudness(const AudioBuffer& input, int sample_rate, double target_lufs, double peak_dbfs) {
    const double current = integrated_loudness_lufs(input, sample_rate);
    AudioBuffer out = apply_gain(input, target_lufs - current, 1.0);
    const double ceiling = std::pow(10.0, peak_dbfs / 20.0);
    const double peak = peak_rms(out).peak;
    if (peak > ceiling && peak > 0) {
        const double scale = ceiling / peak;
        for (double& sample : out.storage()) {
            sample *= scale;
        }
    }
    return out;
}

AudioBuffer trim_silence(const AudioBuffer& input, int sample_rate, double threshold) {
    auto stats = edge_silence(input, sample_rate, threshold);
    const int frame = std::max(1, static_cast<int>(sample_rate * 0.02));
    const std::size_t lead = static_cast<std::size_t>(std::max(0.0, stats.leading_s * sample_rate - 0.05 * sample_rate));
    const std::size_t trail = static_cast<std::size_t>(std::max(0.0, stats.trailing_s * sample_rate - 0.05 * sample_rate));
    (void)frame;
    if (lead + trail >= input.frames()) {
        throw std::invalid_argument("silence trim would remove the whole file");
    }
    const std::size_t keep = input.frames() - lead - trail;
    AudioBuffer out(input.channels(), keep);
    for (std::size_t i = 0; i < keep; ++i) {
        for (int ch = 0; ch < input.channels(); ++ch) {
            out.at(i, ch) = input.at(lead + i, ch);
        }
    }
    return out;
}

AudioBuffer fade_in_out(const AudioBuffer& input, int sample_rate, double fade_in_ms, double fade_out_ms) {
    AudioBuffer out = input;
    const std::size_t n = input.frames();
    if (n < 4) {
        return out;
    }
    const std::size_t fi = std::min(n / 3, static_cast<std::size_t>(std::max(1.0, sample_rate * fade_in_ms / 1000.0)));
    const std::size_t fo = std::min(n / 3, static_cast<std::size_t>(std::max(1.0, sample_rate * fade_out_ms / 1000.0)));
    for (std::size_t i = 0; i < fi; ++i) {
        const double g = static_cast<double>(i) / std::max<std::size_t>(1, fi - 1);
        for (int ch = 0; ch < input.channels(); ++ch) {
            out.at(i, ch) *= g;
        }
    }
    for (std::size_t i = 0; i < fo; ++i) {
        const double g = 1.0 - static_cast<double>(i) / std::max<std::size_t>(1, fo - 1);
        for (int ch = 0; ch < input.channels(); ++ch) {
            out.at(n - fo + i, ch) *= g;
        }
    }
    return out;
}

AudioBuffer crossfade(const AudioBuffer& a, const AudioBuffer& b, int fade_frames) {
    if (a.channels() != b.channels()) {
        throw std::invalid_argument("crossfade channel mismatch");
    }
    fade_frames = std::max(1, fade_frames);
    if (a.frames() < static_cast<std::size_t>(fade_frames) || b.frames() < static_cast<std::size_t>(fade_frames)) {
        throw std::invalid_argument("crossfade region too short");
    }
    const std::size_t out_frames = a.frames() + b.frames() - static_cast<std::size_t>(fade_frames);
    AudioBuffer out(a.channels(), out_frames);
    for (std::size_t i = 0; i < a.frames() - static_cast<std::size_t>(fade_frames); ++i) {
        for (int ch = 0; ch < a.channels(); ++ch) {
            out.at(i, ch) = a.at(i, ch);
        }
    }
    for (int i = 0; i < fade_frames; ++i) {
        const double g = static_cast<double>(i) / fade_frames;
        for (int ch = 0; ch < a.channels(); ++ch) {
            const double left = a.at(a.frames() - static_cast<std::size_t>(fade_frames) + static_cast<std::size_t>(i), ch);
            const double right = b.at(static_cast<std::size_t>(i), ch);
            out.at(a.frames() - static_cast<std::size_t>(fade_frames) + static_cast<std::size_t>(i), ch) = left * (1 - g) + right * g;
        }
    }
    for (std::size_t i = static_cast<std::size_t>(fade_frames); i < b.frames(); ++i) {
        for (int ch = 0; ch < b.channels(); ++ch) {
            out.at(a.frames() - static_cast<std::size_t>(fade_frames) + i, ch) = b.at(i, ch);
        }
    }
    return out;
}

AudioBuffer convert_channels(const AudioBuffer& input, int target_channels) {
    if (target_channels <= 0) {
        throw std::invalid_argument("target channels must be positive");
    }
    if (target_channels == input.channels()) {
        return input;
    }
    AudioBuffer out(target_channels, input.frames());
    for (std::size_t i = 0; i < input.frames(); ++i) {
        if (target_channels == 1) {
            double sum = 0;
            for (int ch = 0; ch < input.channels(); ++ch) {
                sum += input.at(i, ch);
            }
            out.at(i, 0) = sum / input.channels();
        } else if (input.channels() == 1) {
            for (int ch = 0; ch < target_channels; ++ch) {
                out.at(i, ch) = input.at(i, 0);
            }
        } else {
            for (int ch = 0; ch < target_channels; ++ch) {
                out.at(i, ch) = input.at(i, std::min(ch, input.channels() - 1));
            }
        }
    }
    return out;
}

AudioBuffer route_channels(const AudioBuffer& input, const int* order, int order_count) {
    if (order == nullptr || order_count <= 0) {
        throw std::invalid_argument("invalid channel routing");
    }
    AudioBuffer out(order_count, input.frames());
    for (int ch = 0; ch < order_count; ++ch) {
        if (order[ch] < 0 || order[ch] >= input.channels()) {
            throw std::invalid_argument("channel route out of range");
        }
        for (std::size_t i = 0; i < input.frames(); ++i) {
            out.at(i, ch) = input.at(i, order[ch]);
        }
    }
    return out;
}

AudioBuffer reduce_noise(const AudioBuffer& input, int sample_rate, double strength) {
    require_sample_rate(sample_rate);
    strength = std::clamp(strength, 0.0, 1.0);
    // Conservative spectral gate. Quality loss: dull transients and residual musical noise.
    const int n = 1024;
    auto spec = stft(input, n, n / 4, WindowType::Hann);
    if (spec.frames < 4) {
        return input;
    }
    std::vector<double> noise(static_cast<std::size_t>(spec.bins), 0.0);
    const int quiet = std::max(1, spec.frames / 8);
    for (int k = 0; k < spec.bins; ++k) {
        std::vector<double> vals;
        for (int f = 0; f < spec.frames; ++f) {
            vals.push_back(spec.magnitude[static_cast<std::size_t>(f * spec.bins + k)]);
        }
        std::nth_element(vals.begin(), vals.begin() + quiet, vals.end());
        noise[static_cast<std::size_t>(k)] = vals[static_cast<std::size_t>(quiet / 2)];
    }
    for (int f = 0; f < spec.frames; ++f) {
        for (int k = 0; k < spec.bins; ++k) {
            double& mag = spec.magnitude[static_cast<std::size_t>(f * spec.bins + k)];
            const double gain = std::clamp(1.0 - strength * (noise[static_cast<std::size_t>(k)] / std::max(mag, 1e-12)), 0.15, 1.0);
            mag *= gain;
        }
    }
    auto restored = istft(spec, spec.hop, WindowType::Hann, input.channels());
    AudioBuffer out(input.channels(), input.frames());
    for (std::size_t i = 0; i < input.frames(); ++i) {
        for (int ch = 0; ch < input.channels(); ++ch) {
            out.at(i, ch) = i < restored.frames() ? restored.at(i, ch) : input.at(i, ch);
        }
    }
    return out;
}

AudioBuffer fix_loop_seam(const AudioBuffer& input, int sample_rate, double crossfade_ms) {
    const int fade = std::max(4, static_cast<int>(sample_rate * crossfade_ms / 1000.0));
    if (input.frames() <= static_cast<std::size_t>(fade * 3)) {
        throw std::invalid_argument("audio too short for loop crossfade");
    }
    AudioBuffer out(input.channels(), input.frames() - static_cast<std::size_t>(fade));
    for (std::size_t i = 0; i < out.frames(); ++i) {
        for (int ch = 0; ch < input.channels(); ++ch) {
            out.at(i, ch) = input.at(i, ch);
        }
    }
    for (int i = 0; i < fade; ++i) {
        const double g = static_cast<double>(i) / fade;
        for (int ch = 0; ch < input.channels(); ++ch) {
            const double tail = input.at(input.frames() - static_cast<std::size_t>(fade) + static_cast<std::size_t>(i), ch);
            const double head = input.at(static_cast<std::size_t>(i), ch);
            out.at(static_cast<std::size_t>(i), ch) = tail * (1.0 - g) + head * g;
        }
    }
    return out;
}

}  // namespace audioqa
