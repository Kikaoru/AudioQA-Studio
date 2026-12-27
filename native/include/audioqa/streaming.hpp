#pragma once

#include "audioqa/audio_buffer.hpp"

#include <cstddef>
#include <vector>

namespace audioqa {

// Offline/streaming helper. Not a real-time engine: allocation and locks are allowed.
class RingBuffer {
public:
    explicit RingBuffer(std::size_t capacity);
    std::size_t write(const double* data, std::size_t count);
    std::size_t read(double* data, std::size_t count);
    std::size_t size() const { return size_; }
    std::size_t capacity() const { return data_.size(); }

private:
    std::vector<double> data_;
    std::size_t head_ = 0;
    std::size_t tail_ = 0;
    std::size_t size_ = 0;
};

struct StreamStats {
    std::size_t blocks = 0;
    double last_block_ms = 0.0;
};

class StreamProcessor {
public:
    using Callback = void (*)(AudioBuffer&, int sample_rate, void* user);
    StreamProcessor(int sample_rate, int channels, std::size_t block_frames);
    StreamStats process_file_blocks(const AudioBuffer& input, Callback callback, void* user);

private:
    int sample_rate_;
    int channels_;
    std::size_t block_frames_;
};

}  // namespace audioqa
