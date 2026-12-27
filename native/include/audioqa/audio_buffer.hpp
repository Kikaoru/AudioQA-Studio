#pragma once

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <stdexcept>
#include <string>
#include <vector>

namespace audioqa {

enum class SampleFormat { Float32, Float64 };

struct AudioFormat {
    int sample_rate = 48000;
    int channels = 1;
    SampleFormat sample_format = SampleFormat::Float64;
};

struct AudioMetadata {
    AudioFormat format;
    std::size_t frames = 0;
    std::string path;
};

struct ChannelLayout {
    int channels = 1;
    bool interleaved = true;
};

class AudioBuffer {
public:
    AudioBuffer() = default;
    AudioBuffer(int channels, std::size_t frames)
        : channels_(channels), frames_(frames), data_(static_cast<std::size_t>(channels) * frames, 0.0) {
        if (channels <= 0) {
            throw std::invalid_argument("channels must be positive");
        }
    }

    int channels() const { return channels_; }
    std::size_t frames() const { return frames_; }
    std::size_t size() const { return data_.size(); }
    bool empty() const { return data_.empty(); }
    double* data() { return data_.data(); }
    const double* data() const { return data_.data(); }
    std::vector<double>& storage() { return data_; }
    const std::vector<double>& storage() const { return data_; }

    double& at(std::size_t frame, int channel) {
        check_bounds(frame, channel);
        return data_[frame * static_cast<std::size_t>(channels_) + static_cast<std::size_t>(channel)];
    }
    double at(std::size_t frame, int channel) const {
        check_bounds(frame, channel);
        return data_[frame * static_cast<std::size_t>(channels_) + static_cast<std::size_t>(channel)];
    }

    void validate_finite() const {
        for (double sample : data_) {
            if (!std::isfinite(sample)) {
                throw std::invalid_argument("buffer contains NaN or Inf");
            }
        }
    }

    static AudioBuffer from_interleaved(const double* data, std::size_t frames, int channels) {
        if (channels <= 0) {
            throw std::invalid_argument("channels must be positive");
        }
        AudioBuffer buffer(channels, frames);
        if (frames > 0 && data == nullptr) {
            throw std::invalid_argument("null audio pointer");
        }
        if (frames > 0) {
            std::copy(data, data + frames * static_cast<std::size_t>(channels), buffer.data_.begin());
        }
        buffer.validate_finite();
        return buffer;
    }

private:
    void check_bounds(std::size_t frame, int channel) const {
        if (channel < 0 || channel >= channels_ || frame >= frames_) {
            throw std::out_of_range("audio buffer index out of range");
        }
    }

    int channels_ = 1;
    std::size_t frames_ = 0;
    std::vector<double> data_;
};

inline void require_sample_rate(int sample_rate) {
    if (sample_rate < 1000 || sample_rate > 384000) {
        throw std::invalid_argument("illegal sample rate");
    }
}

}  // namespace audioqa
