#pragma once

#include <atomic>
#include <cstddef>
#include <vector>

namespace audioqa {

// Single-producer single-consumer ring. Capacity is rounded up to a power of two.
class LockFreeRingBuffer {
public:
    explicit LockFreeRingBuffer(std::size_t capacity);

    std::size_t write(const float* data, std::size_t count);
    std::size_t read(float* data, std::size_t count);
    std::size_t size() const;
    std::size_t capacity() const { return mask_ + 1; }
    void reset();

private:
    std::vector<float> data_;
    std::size_t mask_ = 0;
    std::atomic<std::size_t> head_{0};
    std::atomic<std::size_t> tail_{0};
};

}  // namespace audioqa
