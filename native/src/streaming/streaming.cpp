#include "audioqa/streaming.hpp"

#include <chrono>
#include <stdexcept>

namespace audioqa {

RingBuffer::RingBuffer(std::size_t capacity) : data_(capacity, 0.0) {
    if (capacity == 0) {
        throw std::invalid_argument("ring buffer capacity must be positive");
    }
}

std::size_t RingBuffer::write(const double* data, std::size_t count) {
    std::size_t written = 0;
    while (written < count && size_ < data_.size()) {
        data_[tail_] = data[written++];
        tail_ = (tail_ + 1) % data_.size();
        ++size_;
    }
    return written;
}

std::size_t RingBuffer::read(double* data, std::size_t count) {
    std::size_t got = 0;
    while (got < count && size_ > 0) {
        data[got++] = data_[head_];
        head_ = (head_ + 1) % data_.size();
        --size_;
    }
    return got;
}

StreamProcessor::StreamProcessor(int sample_rate, int channels, std::size_t block_frames)
    : sample_rate_(sample_rate), channels_(channels), block_frames_(block_frames) {
    require_sample_rate(sample_rate);
    if (channels <= 0 || block_frames == 0) {
        throw std::invalid_argument("invalid stream processor configuration");
    }
}

StreamStats StreamProcessor::process_file_blocks(const AudioBuffer& input, Callback callback, void* user) {
    StreamStats stats;
    for (std::size_t start = 0; start < input.frames(); start += block_frames_) {
        const auto t0 = std::chrono::steady_clock::now();
        const std::size_t n = std::min(block_frames_, input.frames() - start);
        AudioBuffer block(channels_, n);
        for (std::size_t i = 0; i < n; ++i) {
            for (int ch = 0; ch < channels_; ++ch) {
                block.at(i, ch) = input.at(start + i, ch);
            }
        }
        if (callback) {
            callback(block, sample_rate_, user);
        }
        const auto t1 = std::chrono::steady_clock::now();
        stats.last_block_ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
        stats.blocks += 1;
    }
    return stats;
}

}  // namespace audioqa
