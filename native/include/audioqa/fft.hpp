#pragma once

#include "audioqa/audio_buffer.hpp"

#include <complex>
#include <string>
#include <vector>

namespace audioqa {

enum class WindowType { Rectangular, Hann, Hamming, Blackman, BlackmanHarris };

WindowType parse_window(const std::string& name);
std::vector<double> make_window(WindowType type, int size);

void fft_inplace(std::vector<std::complex<double>>& data, bool inverse);
std::vector<std::complex<double>> fft(const std::vector<double>& input);
std::vector<double> ifft_real(const std::vector<std::complex<double>>& input);
std::vector<std::complex<double>> rfft(const std::vector<double>& input);

struct StftResult {
    int fft_size = 0;
    int hop = 0;
    int bins = 0;
    int frames = 0;
    std::vector<double> magnitude;  // frames * bins
};

StftResult stft(const AudioBuffer& buffer, int fft_size, int hop, WindowType window);
AudioBuffer istft(const StftResult& spec, int hop, WindowType window, int channels);
std::vector<double> magnitude(const std::vector<std::complex<double>>& spec);
std::vector<double> power(const std::vector<std::complex<double>>& spec);
std::vector<double> phase(const std::vector<std::complex<double>>& spec);
std::vector<double> psd(const std::vector<double>& frame, int sample_rate, WindowType window);

}  // namespace audioqa
