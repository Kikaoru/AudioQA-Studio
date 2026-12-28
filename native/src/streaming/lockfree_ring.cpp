#include "audioqa/lockfree_ring.hpp"

#include <algorithm>
#include <stdexcept>

namespace audioqa {
namespace {
std::size_t next_pow2(std::size_t value) {
    std::size_t n = 1;
    while (n < value) {
        n <<= 1;
    }
    return n;
}
}  // namespace

LockFreeRingBuffer::LockFreeRingBuffer(std::size_t capacity) {
    if (capacity < 2) {
        throw std::invalid_argument("ring capacity must be at least 2");
    }
    const std::size_t n = next_pow2(capacity);
    data_.assign(n, 0.0f);
    mask_ = n - 1;
}

std::size_t LockFreeRingBuffer::write(const float* data, std::size_t count) {
    const std::size_t head = head_.load(std::memory_order_relaxed);
    const std::size_t tail = tail_.load(std::memory_order_acquire);
    const std::size_t free = capacity() - (head - tail);
    const std::size_t n = std::min(count, free);
    for (std::size_t i = 0; i < n; ++i) {
        data_[(head + i) & mask_] = data[i];
    }
    head_.store(head + n, std::memory_order_release);
    return n;
}

std::size_t LockFreeRingBuffer::read(float* data, std::size_t count) {
    const std::size_t tail = tail_.load(std::memory_order_relaxed);
    const std::size_t head = head_.load(std::memory_order_acquire);
    const std::size_t avail = head - tail;
    const std::size_t n = std::min(count, avail);
    for (std::size_t i = 0; i < n; ++i) {
        data[i] = data_[(tail + i) & mask_];
    }
    tail_.store(tail + n, std::memory_order_release);
    return n;
}

std::size_t LockFreeRingBuffer::size() const {
    return head_.load(std::memory_order_acquire) - tail_.load(std::memory_order_acquire);
}

void LockFreeRingBuffer::reset() {
    head_.store(0, std::memory_order_relaxed);
    tail_.store(0, std::memory_order_relaxed);
}

}  // namespace audioqa
