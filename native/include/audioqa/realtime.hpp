#pragma once

#include "audioqa/lockfree_ring.hpp"

#include <atomic>
#include <cstdint>
#include <string>
#include <vector>

namespace audioqa {

enum class StreamState { Stopped, Running, Paused, Error };

struct DeviceInfo {
    std::string id;
    std::string name;
    std::string host_api;
    bool is_input = false;
    bool is_output = false;
    bool is_default = false;
    bool loopback = false;
    int max_channels = 0;
    std::vector<int> sample_rates;
    std::vector<int> buffer_sizes;
};

struct DeviceList {
    bool backend_available = false;
    bool loopback_supported = false;
    std::string backend = "miniaudio";
    std::string host_api;
    std::string error;
    std::vector<DeviceInfo> inputs;
    std::vector<DeviceInfo> outputs;
};

struct StreamConfig {
    std::string input_id;
    std::string output_id;
    int sample_rate = 48000;
    int channels = 2;
    int buffer_frames = 256;
    bool loopback = false;
    bool synthetic = false;
    float synthetic_hz = 440.0f;
};

struct LiveMeters {
    float peak = 0;
    float rms = 0;
    float dc = 0;
    float clipped_fraction = 0;
    float crest = 0;
    float balance = 0;
    float phase = 0;
    float noise_floor_db = -240;
    float hum_ratio_50 = 0;
    float hum_ratio_60 = 0;
    float momentary_lufs = -240;
    float short_term_lufs = -240;
    float integrated_lufs = -240;
    float true_peak = 0;
    float silence_s = 0;
    bool dropout = false;
    bool momentary_ready = false;
    bool short_term_ready = false;
    bool integrated_ready = false;
    double window_s = 0;
    std::string state = "idle";
};

struct EngineStats {
    StreamState state = StreamState::Stopped;
    std::string message;
    double callback_ms = 0;
    double callback_p50_ms = 0;
    double callback_p95_ms = 0;
    double callback_p99_ms = 0;
    double callback_max_ms = 0;
    double buffer_duration_ms = 0;
    double dsp_ms = 0;
    double software_latency_ms = 0;
    std::uint64_t callbacks = 0;
    std::uint64_t underruns = 0;
    std::uint64_t overruns = 0;
    std::uint64_t dropped_frames = 0;
    int sample_rate = 0;
    int buffer_frames = 0;
    int channels = 0;
    int algorithm_latency_samples = 0;
};

struct ProcessorSlot {
    std::string type;
    bool enabled = true;
    float p0 = 0;
    float p1 = 0;
    float p2 = 0;
    float p3 = 0;
};

struct ProbeResult {
    bool ok = false;
    std::string error;
    int sample_rate = 0;
    int buffer_frames = 0;
    int channels = 0;
    std::vector<int> supported_rates;
    std::vector<int> supported_buffers;
};

DeviceList list_devices();
std::string probe_device(const StreamConfig& config);
ProbeResult probe_device_ex(const StreamConfig& config);
int processor_latency_samples(const std::string& type);

class AudioDeviceManager {
public:
    DeviceList enumerate() const { return list_devices(); }
    ProbeResult probe(const StreamConfig& config) const { return probe_device_ex(config); }
};

class ParameterManager {
public:
    void set(int index, int param, float value);
    float get(int index, int param) const;

private:
    std::atomic<float> values_[16][4]{};
};

class LatencyTracker {
public:
    void observe(double callback_ms);
    void reset();
    double last() const { return last_.load(std::memory_order_relaxed); }
    double percentile(double p) const;
    double max_ms() const { return max_.load(std::memory_order_relaxed); }
    std::uint64_t count() const { return count_.load(std::memory_order_relaxed); }

private:
    double samples_[4096]{};
    std::atomic<std::uint64_t> count_{0};
    std::atomic<double> last_{0};
    std::atomic<double> max_{0};
};

class RealtimeEngine {
public:
    RealtimeEngine();
    ~RealtimeEngine();

    RealtimeEngine(const RealtimeEngine&) = delete;
    RealtimeEngine& operator=(const RealtimeEngine&) = delete;

    std::string start(const StreamConfig& config);
    void pause();
    void resume();
    void stop();

    void set_chain(const std::vector<ProcessorSlot>& chain);
    std::vector<ProcessorSlot> chain() const;
    void set_chain_bypass(bool bypass);
    void set_processor_enabled(int index, bool enabled);
    void set_parameter(int index, int param, float value);
    void set_input_gain_db(float db);
    void set_output_gain_db(float db);
    void set_monitor(bool enabled);
    void set_before_after(bool before);

    EngineStats stats() const;
    LiveMeters meters() const;
    std::vector<float> latest_block() const;
    std::vector<float> latest_input_block() const;
    std::vector<float> spectrum() const;
    std::vector<float> drain_record(int max_samples);
    std::vector<float> drain_analysis(int max_samples);

    void process_offline_block(const float* input, float* output, int frames);

    LockFreeRingBuffer& analysis_ring() { return analysis_ring_; }
    LockFreeRingBuffer& record_ring() { return record_ring_; }

    struct Impl;

private:
    Impl* impl_;
    LockFreeRingBuffer analysis_ring_;
    LockFreeRingBuffer record_ring_;
};

using AudioStream = RealtimeEngine;
using ProcessingGraph = RealtimeEngine;
using AudioMonitor = RealtimeEngine;
using RealTimeProcessor = RealtimeEngine;
using StatefulDSPProcessor = ProcessorSlot;

}  // namespace audioqa
