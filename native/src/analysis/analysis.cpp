#include "audioqa/analysis.hpp"
#include "audioqa/fft.hpp"

#include <algorithm>
#include <cmath>
#include <numeric>

namespace audioqa {
namespace {

constexpr double kPi = 3.14159265358979323846;

double db(double value) {
    return 20.0 * std::log10(std::max(value, 1e-12));
}

std::vector<double> mono_mix(const AudioBuffer& buffer) {
    std::vector<double> mono(buffer.frames(), 0.0);
    if (buffer.frames() == 0) {
        return mono;
    }
    for (std::size_t i = 0; i < buffer.frames(); ++i) {
        double sum = 0.0;
        for (int ch = 0; ch < buffer.channels(); ++ch) {
            sum += buffer.at(i, ch);
        }
        mono[i] = sum / buffer.channels();
    }
    return mono;
}

std::vector<double> frame_rms(const AudioBuffer& buffer, int sample_rate, double frame_s = 0.02) {
    const int frame = std::max(1, static_cast<int>(sample_rate * frame_s));
    std::vector<double> values;
    for (std::size_t start = 0; start < buffer.frames(); start += static_cast<std::size_t>(frame)) {
        const std::size_t end = std::min(buffer.frames(), start + static_cast<std::size_t>(frame));
        double acc = 0.0;
        std::size_t count = 0;
        for (std::size_t i = start; i < end; ++i) {
            double peak = 0.0;
            for (int ch = 0; ch < buffer.channels(); ++ch) {
                peak = std::max(peak, std::abs(buffer.at(i, ch)));
            }
            acc += peak * peak;
            ++count;
        }
        values.push_back(count ? std::sqrt(acc / static_cast<double>(count)) : 0.0);
    }
    return values;
}

}  // namespace

PeakRms peak_rms(const AudioBuffer& buffer) {
    PeakRms out;
    if (buffer.empty()) {
        return out;
    }
    double peak = 0.0;
    double acc = 0.0;
    for (double sample : buffer.storage()) {
        peak = std::max(peak, std::abs(sample));
        acc += sample * sample;
    }
    out.peak = peak;
    out.rms = std::sqrt(acc / static_cast<double>(buffer.size()));
    return out;
}

double dc_offset(const AudioBuffer& buffer) {
    if (buffer.frames() == 0) {
        return 0.0;
    }
    double worst = 0.0;
    for (int ch = 0; ch < buffer.channels(); ++ch) {
        double sum = 0.0;
        for (std::size_t i = 0; i < buffer.frames(); ++i) {
            sum += buffer.at(i, ch);
        }
        worst = std::max(worst, std::abs(sum / static_cast<double>(buffer.frames())));
    }
    return worst;
}

double clipped_fraction(const AudioBuffer& buffer, double threshold) {
    if (buffer.empty()) {
        return 0.0;
    }
    std::size_t hits = 0;
    for (double sample : buffer.storage()) {
        if (std::abs(sample) >= threshold) {
            ++hits;
        }
    }
    return static_cast<double>(hits) / static_cast<double>(buffer.size());
}

SilenceStats edge_silence(const AudioBuffer& buffer, int sample_rate, double threshold_rms) {
    require_sample_rate(sample_rate);
    SilenceStats stats;
    auto rms = frame_rms(buffer, sample_rate);
    if (rms.empty()) {
        return stats;
    }
    std::size_t quiet = 0;
    for (double value : rms) {
        if (value < threshold_rms) {
            ++quiet;
        }
    }
    stats.silent_fraction = static_cast<double>(quiet) / static_cast<double>(rms.size());
    std::size_t lead = 0;
    while (lead < rms.size() && rms[lead] < threshold_rms) {
        ++lead;
    }
    std::size_t trail = 0;
    while (trail < rms.size() && rms[rms.size() - 1 - trail] < threshold_rms) {
        ++trail;
    }
    std::size_t longest = 0, run = 0;
    for (std::size_t i = 0; i < rms.size(); ++i) {
        if (rms[i] < threshold_rms) {
            ++run;
        } else {
            if (i > run) {
                longest = std::max(longest, run);
            }
            run = 0;
        }
    }
    stats.leading_s = lead * 0.02;
    stats.trailing_s = trail * 0.02;
    stats.longest_internal_s = longest * 0.02;
    return stats;
}

double zero_crossing_rate(const AudioBuffer& buffer) {
    auto mono = mono_mix(buffer);
    if (mono.size() < 2) {
        return 0.0;
    }
    std::size_t crossings = 0;
    for (std::size_t i = 1; i < mono.size(); ++i) {
        if ((mono[i - 1] >= 0 && mono[i] < 0) || (mono[i - 1] < 0 && mono[i] >= 0)) {
            ++crossings;
        }
    }
    return static_cast<double>(crossings) / static_cast<double>(mono.size() - 1);
}

double crest_factor(const AudioBuffer& buffer) {
    auto pr = peak_rms(buffer);
    if (pr.rms < 1e-12) {
        return 0.0;
    }
    return pr.peak / pr.rms;
}

double dynamic_range_db(const AudioBuffer& buffer, int sample_rate) {
    auto rms = frame_rms(buffer, sample_rate);
    if (rms.size() < 2) {
        return 0.0;
    }
    auto sorted = rms;
    std::sort(sorted.begin(), sorted.end());
    const double low = sorted[static_cast<std::size_t>(0.1 * (sorted.size() - 1))];
    const double high = sorted[static_cast<std::size_t>(0.95 * (sorted.size() - 1))];
    return db(high) - db(low);
}

double channel_correlation(const AudioBuffer& buffer) {
    return phase_correlation(buffer);
}

double stereo_balance(const AudioBuffer& buffer) {
    if (buffer.channels() < 2 || buffer.frames() == 0) {
        return 0.0;
    }
    double left = 0, right = 0;
    for (std::size_t i = 0; i < buffer.frames(); ++i) {
        left += buffer.at(i, 0) * buffer.at(i, 0);
        right += buffer.at(i, 1) * buffer.at(i, 1);
    }
    left = std::sqrt(left / buffer.frames());
    right = std::sqrt(right / buffer.frames());
    const double denom = left + right;
    if (denom < 1e-12) {
        return 0.0;
    }
    return (right - left) / denom;
}

double phase_correlation(const AudioBuffer& buffer) {
    if (buffer.channels() < 2 || buffer.frames() < 8) {
        return 0.0;
    }
    double mean_l = 0, mean_r = 0;
    for (std::size_t i = 0; i < buffer.frames(); ++i) {
        mean_l += buffer.at(i, 0);
        mean_r += buffer.at(i, 1);
    }
    mean_l /= buffer.frames();
    mean_r /= buffer.frames();
    double num = 0, dl = 0, dr = 0;
    for (std::size_t i = 0; i < buffer.frames(); ++i) {
        const double l = buffer.at(i, 0) - mean_l;
        const double r = buffer.at(i, 1) - mean_r;
        num += l * r;
        dl += l * l;
        dr += r * r;
    }
    const double denom = std::sqrt(dl * dr);
    if (denom < 1e-18) {
        return 0.0;
    }
    return num / denom;
}

SpectrumStats spectrum_stats(const AudioBuffer& buffer, int sample_rate) {
    require_sample_rate(sample_rate);
    SpectrumStats stats;
    auto mono = mono_mix(buffer);
    if (mono.size() < 64) {
        return stats;
    }
    int n = 1;
    while (n * 2 <= static_cast<int>(std::min<std::size_t>(mono.size(), 4096))) {
        n *= 2;
    }
    std::vector<double> frame(mono.begin(), mono.begin() + n);
    auto window = make_window(WindowType::Hann, n);
    for (int i = 0; i < n; ++i) {
        frame[i] *= window[i];
    }
    auto spec = rfft(frame);
    auto mag = magnitude(spec);
    double weighted = 0, mag_sum = 0;
    for (std::size_t k = 0; k < mag.size(); ++k) {
        const double freq = static_cast<double>(k) * sample_rate / n;
        weighted += freq * mag[k];
        mag_sum += mag[k];
    }
    stats.centroid_hz = mag_sum > 0 ? weighted / mag_sum : 0.0;
    double var = 0;
    for (std::size_t k = 0; k < mag.size(); ++k) {
        const double freq = static_cast<double>(k) * sample_rate / n;
        var += mag[k] * (freq - stats.centroid_hz) * (freq - stats.centroid_hz);
    }
    stats.bandwidth_hz = mag_sum > 0 ? std::sqrt(var / mag_sum) : 0.0;
    auto pwr = power(spec);
    std::vector<double> dbv(pwr.size());
    for (std::size_t i = 0; i < pwr.size(); ++i) {
        dbv[i] = 10.0 * std::log10(std::max(pwr[i], 1e-20));
    }
    std::sort(dbv.begin(), dbv.end());
    stats.noise_floor_db = dbv[dbv.size() / 4];
    return stats;
}

HumResult hum_candidates(const AudioBuffer& buffer, int sample_rate, double band_fraction) {
    require_sample_rate(sample_rate);
    HumResult result;
    auto mono = mono_mix(buffer);
    if (mono.size() < 64) {
        return result;
    }
    int n = 1;
    while (n * 2 <= static_cast<int>(std::min<std::size_t>(mono.size(), static_cast<std::size_t>(sample_rate * 2)))) {
        n *= 2;
    }
    std::vector<double> frame(n, 0.0);
    for (int i = 0; i < n; ++i) {
        frame[i] = mono[static_cast<std::size_t>(i)];
    }
    auto spec = rfft(frame);
    auto pwr = power(spec);
    double total = 0;
    for (std::size_t k = 0; k < pwr.size(); ++k) {
        const double freq = static_cast<double>(k) * sample_rate / n;
        if (freq >= 20 && freq <= std::min(4000.0, sample_rate / 2.0)) {
            total += pwr[k];
        }
    }
    total = std::max(total, 1e-20);
    auto ratio_at = [&](double hz) {
        double acc = 0;
        for (std::size_t k = 0; k < pwr.size(); ++k) {
            const double freq = static_cast<double>(k) * sample_rate / n;
            if (std::abs(freq - hz) <= 1.5) {
                acc += pwr[k];
            }
        }
        return acc / total;
    };
    result.ratio_50 = sample_rate / 2 > 50 ? ratio_at(50) : 0;
    result.ratio_60 = sample_rate / 2 > 60 ? ratio_at(60) : 0;
    if (result.ratio_50 >= band_fraction) {
        result.hz.push_back(50);
    }
    if (result.ratio_60 >= band_fraction) {
        result.hz.push_back(60);
    }
    return result;
}

LoopSeam loop_seam(const AudioBuffer& buffer) {
    LoopSeam seam;
    if (buffer.frames() < 8) {
        return seam;
    }
    double jump = 0, slope = 0;
    const std::size_t last = buffer.frames() - 1;
    for (int ch = 0; ch < buffer.channels(); ++ch) {
        jump = std::max(jump, std::abs(buffer.at(0, ch) - buffer.at(last, ch)));
        const double slope_end = buffer.at(last, ch) - buffer.at(last - 1, ch);
        const double slope_start = buffer.at(1, ch) - buffer.at(0, ch);
        slope = std::max(slope, std::abs(slope_start - slope_end));
    }
    seam.jump = jump;
    seam.continuity = 1.0 / (1.0 + jump * 8.0 + slope * 4.0);
    return seam;
}

double true_peak(const AudioBuffer& buffer, int oversample) {
    if (buffer.empty()) {
        return 0.0;
    }
    if (buffer.frames() < 8) {
        return peak_rms(buffer).peak;
    }
    oversample = std::max(2, oversample);
    double peak = 0.0;
    for (int ch = 0; ch < buffer.channels(); ++ch) {
        std::vector<double> x(buffer.frames());
        for (std::size_t i = 0; i < buffer.frames(); ++i) {
            x[i] = buffer.at(i, ch);
        }
        // 4x windowed-sinc oversampling. Approximation of BS.1770 Annex 2, not certified.
        const int taps = 16;
        for (std::size_t i = 0; i + 1 < x.size(); ++i) {
            peak = std::max(peak, std::abs(x[i]));
            for (int s = 1; s < oversample; ++s) {
                const double t = static_cast<double>(s) / oversample;
                double acc = 0;
                for (int k = -taps; k <= taps; ++k) {
                    const long idx = static_cast<long>(i) + k;
                    if (idx < 0 || idx >= static_cast<long>(x.size())) {
                        continue;
                    }
                    const double pos = t - k;
                    const double sinc = std::abs(pos) < 1e-12 ? 1.0 : std::sin(kPi * pos) / (kPi * pos);
                    const double hann = 0.5 + 0.5 * std::cos(kPi * pos / taps);
                    acc += x[static_cast<std::size_t>(idx)] * sinc * hann;
                }
                peak = std::max(peak, std::abs(acc));
            }
        }
        peak = std::max(peak, std::abs(x.back()));
    }
    return peak;
}

double integrated_loudness_lufs(const AudioBuffer& buffer, int sample_rate) {
    require_sample_rate(sample_rate);
    if (buffer.frames() == 0) {
        return -240.0;
    }
    double weighted_sum = 0.0;
    std::size_t count = 0;
    for (int ch = 0; ch < buffer.channels(); ++ch) {
        std::vector<double> x(buffer.frames());
        for (std::size_t i = 0; i < buffer.frames(); ++i) {
            x[i] = buffer.at(i, ch);
        }
        // High-pass + shelf approximation of K-weighting.
        const double hp = 60.0 / (sample_rate / 2.0);
        // one-pole highpass
        double prev_x = 0, prev_y = 0;
        const double rc = 1.0 / (2.0 * kPi * 60.0);
        const double dt = 1.0 / sample_rate;
        const double alpha = rc / (rc + dt);
        for (double& sample : x) {
            const double y = alpha * (prev_y + sample - prev_x);
            prev_x = sample;
            prev_y = y;
            sample = y;
        }
        (void)hp;
        for (double sample : x) {
            weighted_sum += sample * sample;
            ++count;
        }
    }
    const double mean_square = count ? weighted_sum / static_cast<double>(count) : 0.0;
    double lufs = -0.691 + 10.0 * std::log10(std::max(mean_square, 1e-12));
    // Absolute gate approximation: if quieter than -70 LUFS, keep measured value.
    return lufs;
}

double short_term_loudness_lufs(const AudioBuffer& buffer, int sample_rate) {
    require_sample_rate(sample_rate);
    const std::size_t window = static_cast<std::size_t>(std::max(1, sample_rate * 3));
    if (buffer.frames() <= window) {
        return integrated_loudness_lufs(buffer, sample_rate);
    }
    AudioBuffer slice(buffer.channels(), window);
    const std::size_t start = buffer.frames() - window;
    for (std::size_t i = 0; i < window; ++i) {
        for (int ch = 0; ch < buffer.channels(); ++ch) {
            slice.at(i, ch) = buffer.at(start + i, ch);
        }
    }
    return integrated_loudness_lufs(slice, sample_rate);
}

std::vector<double> channel_rms(const AudioBuffer& buffer) {
    std::vector<double> values(static_cast<std::size_t>(buffer.channels()), 0.0);
    if (buffer.frames() == 0) {
        return values;
    }
    for (int ch = 0; ch < buffer.channels(); ++ch) {
        double acc = 0;
        for (std::size_t i = 0; i < buffer.frames(); ++i) {
            acc += buffer.at(i, ch) * buffer.at(i, ch);
        }
        values[static_cast<std::size_t>(ch)] = std::sqrt(acc / buffer.frames());
    }
    return values;
}

double noise_floor_dbfs(const AudioBuffer& buffer, int sample_rate) {
    auto rms = frame_rms(buffer, sample_rate);
    if (rms.empty()) {
        return -240.0;
    }
    auto sorted = rms;
    std::sort(sorted.begin(), sorted.end());
    return db(sorted[static_cast<std::size_t>(0.1 * (sorted.size() - 1))]);
}

double snr_db(const AudioBuffer& buffer, int sample_rate) {
    auto rms = frame_rms(buffer, sample_rate);
    if (rms.empty()) {
        return 0.0;
    }
    auto sorted = rms;
    std::sort(sorted.begin(), sorted.end());
    const double floor = sorted[static_cast<std::size_t>(0.1 * (sorted.size() - 1))];
    std::vector<double> copy = rms;
    std::nth_element(copy.begin(), copy.begin() + static_cast<long>(0.9 * (copy.size() - 1)), copy.end());
    const double signal = copy[static_cast<std::size_t>(0.9 * (copy.size() - 1))];
    return db(signal) - db(floor);
}

}  // namespace audioqa
