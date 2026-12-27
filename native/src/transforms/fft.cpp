#include "audioqa/fft.hpp"

#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace audioqa {
namespace {
constexpr double kPi = 3.14159265358979323846;

int next_pow2(int n) {
    int p = 1;
    while (p < n) {
        p *= 2;
    }
    return p;
}
}  // namespace

WindowType parse_window(const std::string& name) {
    if (name == "rectangular" || name == "rect") return WindowType::Rectangular;
    if (name == "hann" || name == "hanning") return WindowType::Hann;
    if (name == "hamming") return WindowType::Hamming;
    if (name == "blackman") return WindowType::Blackman;
    if (name == "blackman-harris" || name == "blackmanharris") return WindowType::BlackmanHarris;
    throw std::invalid_argument("unknown window");
}

std::vector<double> make_window(WindowType type, int size) {
    if (size <= 0) {
        throw std::invalid_argument("window size must be positive");
    }
    std::vector<double> w(static_cast<std::size_t>(size), 1.0);
    if (size == 1) {
        return w;
    }
    for (int n = 0; n < size; ++n) {
        const double x = 2.0 * kPi * n / (size - 1);
        switch (type) {
        case WindowType::Rectangular:
            w[n] = 1.0;
            break;
        case WindowType::Hann:
            w[n] = 0.5 - 0.5 * std::cos(x);
            break;
        case WindowType::Hamming:
            w[n] = 0.54 - 0.46 * std::cos(x);
            break;
        case WindowType::Blackman:
            w[n] = 0.42 - 0.5 * std::cos(x) + 0.08 * std::cos(2 * x);
            break;
        case WindowType::BlackmanHarris:
            w[n] = 0.35875 - 0.48829 * std::cos(x) + 0.14128 * std::cos(2 * x) - 0.01168 * std::cos(3 * x);
            break;
        }
    }
    return w;
}

void fft_inplace(std::vector<std::complex<double>>& data, bool inverse) {
    const std::size_t n = data.size();
    if (n == 0 || (n & (n - 1)) != 0) {
        throw std::invalid_argument("FFT size must be a power of two");
    }
    for (std::size_t i = 1, j = 0; i < n; ++i) {
        std::size_t bit = n >> 1;
        for (; j & bit; bit >>= 1) {
            j ^= bit;
        }
        j ^= bit;
        if (i < j) {
            std::swap(data[i], data[j]);
        }
    }
    for (std::size_t len = 2; len <= n; len <<= 1) {
        const double ang = 2.0 * kPi / static_cast<double>(len) * (inverse ? 1.0 : -1.0);
        const std::complex<double> wlen(std::cos(ang), std::sin(ang));
        for (std::size_t i = 0; i < n; i += len) {
            std::complex<double> w(1.0, 0.0);
            for (std::size_t j = 0; j < len / 2; ++j) {
                auto u = data[i + j];
                auto v = data[i + j + len / 2] * w;
                data[i + j] = u + v;
                data[i + j + len / 2] = u - v;
                w *= wlen;
            }
        }
    }
    if (inverse) {
        for (auto& value : data) {
            value /= static_cast<double>(n);
        }
    }
}

std::vector<std::complex<double>> fft(const std::vector<double>& input) {
    const int n = next_pow2(static_cast<int>(std::max<std::size_t>(1, input.size())));
    std::vector<std::complex<double>> data(static_cast<std::size_t>(n));
    for (std::size_t i = 0; i < input.size(); ++i) {
        data[i] = input[i];
    }
    fft_inplace(data, false);
    return data;
}

std::vector<double> ifft_real(const std::vector<std::complex<double>>& input) {
    auto data = input;
    if (data.empty() || (data.size() & (data.size() - 1)) != 0) {
        throw std::invalid_argument("IFFT size must be a power of two");
    }
    fft_inplace(data, true);
    std::vector<double> out(data.size());
    for (std::size_t i = 0; i < data.size(); ++i) {
        out[i] = data[i].real();
    }
    return out;
}

std::vector<std::complex<double>> rfft(const std::vector<double>& input) {
    auto full = fft(input);
    const std::size_t bins = full.size() / 2 + 1;
    return std::vector<std::complex<double>>(full.begin(), full.begin() + static_cast<long>(bins));
}

StftResult stft(const AudioBuffer& buffer, int fft_size, int hop, WindowType window) {
    if (fft_size <= 0 || hop <= 0) {
        throw std::invalid_argument("fft_size and hop must be positive");
    }
    const int n = next_pow2(fft_size);
    auto win = make_window(window, n);
    StftResult result;
    result.fft_size = n;
    result.hop = hop;
    result.bins = n / 2 + 1;
    std::vector<double> mono(buffer.frames(), 0.0);
    for (std::size_t i = 0; i < buffer.frames(); ++i) {
        double sum = 0;
        for (int ch = 0; ch < buffer.channels(); ++ch) {
            sum += buffer.at(i, ch);
        }
        mono[i] = buffer.channels() ? sum / buffer.channels() : 0.0;
    }
    for (std::size_t start = 0; start < mono.size(); start += static_cast<std::size_t>(hop)) {
        std::vector<double> frame(static_cast<std::size_t>(n), 0.0);
        for (int i = 0; i < n; ++i) {
            const std::size_t idx = start + static_cast<std::size_t>(i);
            if (idx < mono.size()) {
                frame[static_cast<std::size_t>(i)] = mono[idx] * win[static_cast<std::size_t>(i)];
            }
        }
        auto spec = rfft(frame);
        auto mag = magnitude(spec);
        result.magnitude.insert(result.magnitude.end(), mag.begin(), mag.end());
        result.frames += 1;
        if (start + static_cast<std::size_t>(n) >= mono.size()) {
            break;
        }
    }
    return result;
}

AudioBuffer istft(const StftResult& spec, int hop, WindowType window, int channels) {
    if (spec.frames <= 0) {
        return AudioBuffer(std::max(1, channels), 0);
    }
    const int n = spec.fft_size;
    auto win = make_window(window, n);
    const std::size_t out_frames = static_cast<std::size_t>((spec.frames - 1) * hop + n);
    std::vector<double> acc(out_frames, 0.0);
    std::vector<double> norm(out_frames, 0.0);
    for (int f = 0; f < spec.frames; ++f) {
        std::vector<std::complex<double>> full(static_cast<std::size_t>(n));
        for (int k = 0; k < spec.bins; ++k) {
            const double mag = spec.magnitude[static_cast<std::size_t>(f * spec.bins + k)];
            full[static_cast<std::size_t>(k)] = mag;
            if (k > 0 && k < n / 2) {
                full[static_cast<std::size_t>(n - k)] = mag;
            }
        }
        auto time = ifft_real(full);
        const std::size_t start = static_cast<std::size_t>(f * hop);
        for (int i = 0; i < n; ++i) {
            acc[start + static_cast<std::size_t>(i)] += time[static_cast<std::size_t>(i)] * win[static_cast<std::size_t>(i)];
            norm[start + static_cast<std::size_t>(i)] += win[static_cast<std::size_t>(i)] * win[static_cast<std::size_t>(i)];
        }
    }
    AudioBuffer out(std::max(1, channels), out_frames);
    for (std::size_t i = 0; i < out_frames; ++i) {
        const double sample = norm[i] > 1e-12 ? acc[i] / norm[i] : 0.0;
        for (int ch = 0; ch < out.channels(); ++ch) {
            out.at(i, ch) = sample;
        }
    }
    return out;
}

std::vector<double> magnitude(const std::vector<std::complex<double>>& spec) {
    std::vector<double> out(spec.size());
    for (std::size_t i = 0; i < spec.size(); ++i) {
        out[i] = std::abs(spec[i]);
    }
    return out;
}

std::vector<double> power(const std::vector<std::complex<double>>& spec) {
    std::vector<double> out(spec.size());
    for (std::size_t i = 0; i < spec.size(); ++i) {
        out[i] = std::norm(spec[i]);
    }
    return out;
}

std::vector<double> phase(const std::vector<std::complex<double>>& spec) {
    std::vector<double> out(spec.size());
    for (std::size_t i = 0; i < spec.size(); ++i) {
        out[i] = std::arg(spec[i]);
    }
    return out;
}

std::vector<double> psd(const std::vector<double>& frame, int sample_rate, WindowType window) {
    require_sample_rate(sample_rate);
    auto win = make_window(window, static_cast<int>(frame.size()));
    std::vector<double> windowed = frame;
    double win_power = 0;
    for (std::size_t i = 0; i < windowed.size(); ++i) {
        windowed[i] *= win[i];
        win_power += win[i] * win[i];
    }
    auto spec = rfft(windowed);
    auto pwr = power(spec);
    const double scale = 1.0 / (sample_rate * std::max(win_power, 1e-12));
    for (double& value : pwr) {
        value *= scale;
    }
    return pwr;
}

}  // namespace audioqa
