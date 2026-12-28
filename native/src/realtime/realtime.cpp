#if defined(_WIN32) && !defined(NOMINMAX)
// Keep windows.h (included by miniaudio) from redefining std::min and std::max.
#define NOMINMAX
#endif

#include "audioqa/realtime.hpp"
#include "audioqa/fft.hpp"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <thread>
#include <vector>

#define MA_NO_ENCODING
#define MA_NO_DECODING
#define MINIAUDIO_IMPLEMENTATION
#include "miniaudio.h"

namespace audioqa {
namespace {

constexpr double kPi = 3.14159265358979323846;
constexpr int kMaxProcessors = 16;
constexpr int kMaxFrames = 1024;
constexpr int kMaxChannels = 2;
constexpr int kMaxSamples = kMaxFrames * kMaxChannels;
constexpr int kSpectrumSize = 256;

float db_to_lin(float db) {
    return std::pow(10.0f, db / 20.0f);
}

float lin_to_db(float value) {
    return 20.0f * std::log10(std::max(value, 1.0e-12f));
}

bool is_null_device(const std::string& name) {
    return name.find("Discard all samples") != std::string::npos
        || name.find("Null") != std::string::npos
        || name.find("null") != std::string::npos;
}

std::string device_id_string(ma_backend backend, const ma_device_id& id, const char* name) {
    char buf[320];
    switch (backend) {
    case ma_backend_alsa:
    case ma_backend_pulseaudio:
    case ma_backend_jack:
        std::snprintf(buf, sizeof(buf), "%s", id.alsa);
        if (buf[0] != '\0') {
            return buf;
        }
        break;
    default:
        break;
    }
    return name ? std::string(name) : std::string();
}

struct BiquadState {
    float b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0;
    float z1[kMaxChannels] = {};
    float z2[kMaxChannels] = {};

    void reset() {
        for (int ch = 0; ch < kMaxChannels; ++ch) {
            z1[ch] = 0;
            z2[ch] = 0;
        }
    }

    float process(int ch, float x) {
        const float y = b0 * x + z1[ch];
        z1[ch] = b1 * x - a1 * y + z2[ch];
        z2[ch] = b2 * x - a2 * y;
        return y;
    }
};

void design_biquad(BiquadState& filter, const std::string& type, int sample_rate, float freq, float q, float gain_db) {
    freq = std::clamp(freq, 10.0f, sample_rate * 0.45f);
    q = std::max(q, 0.05f);
    const float w0 = static_cast<float>(2.0 * kPi * freq / sample_rate);
    const float cosw = std::cos(w0);
    const float sinw = std::sin(w0);
    const float alpha = sinw / (2.0f * q);
    const float A = std::pow(10.0f, gain_db / 40.0f);
    float b0 = 1, b1 = 0, b2 = 0, a0 = 1, a1 = 0, a2 = 0;
    if (type == "highpass") {
        b0 = (1 + cosw) / 2;
        b1 = -(1 + cosw);
        b2 = (1 + cosw) / 2;
        a0 = 1 + alpha;
        a1 = -2 * cosw;
        a2 = 1 - alpha;
    } else if (type == "lowpass") {
        b0 = (1 - cosw) / 2;
        b1 = 1 - cosw;
        b2 = (1 - cosw) / 2;
        a0 = 1 + alpha;
        a1 = -2 * cosw;
        a2 = 1 - alpha;
    } else if (type == "bandpass") {
        b0 = alpha;
        b1 = 0;
        b2 = -alpha;
        a0 = 1 + alpha;
        a1 = -2 * cosw;
        a2 = 1 - alpha;
    } else if (type == "notch" || type == "hum50" || type == "hum60") {
        b0 = 1;
        b1 = -2 * cosw;
        b2 = 1;
        a0 = 1 + alpha;
        a1 = -2 * cosw;
        a2 = 1 - alpha;
    } else {
        b0 = 1 + alpha * A;
        b1 = -2 * cosw;
        b2 = 1 - alpha * A;
        a0 = 1 + alpha / A;
        a1 = -2 * cosw;
        a2 = 1 - alpha / A;
    }
    filter.b0 = b0 / a0;
    filter.b1 = b1 / a0;
    filter.b2 = b2 / a0;
    filter.a1 = a1 / a0;
    filter.a2 = a2 / a0;
}

struct ProcessorRuntime {
    ProcessorSlot slot;
    BiquadState filter;
    float env = 0;
    float gain = 1;
    float dc_x[kMaxChannels] = {};
    float dc_y[kMaxChannels] = {};
    float smooth[4] = {};
};

void prepare_processor(ProcessorRuntime& runtime, int sample_rate) {
    const auto& slot = runtime.slot;
    runtime.smooth[0] = slot.p0;
    runtime.smooth[1] = slot.p1;
    runtime.smooth[2] = slot.p2;
    runtime.smooth[3] = slot.p3;
    if (slot.type == "highpass" || slot.type == "lowpass" || slot.type == "bandpass" || slot.type == "notch" || slot.type == "eq") {
        design_biquad(runtime.filter, slot.type, sample_rate, slot.p0 > 0 ? slot.p0 : 1000.0f, slot.p1 > 0 ? slot.p1 : 0.707f, slot.p2);
    } else if (slot.type == "hum50") {
        design_biquad(runtime.filter, "hum50", sample_rate, 50.0f, 30.0f, 0);
    } else if (slot.type == "hum60") {
        design_biquad(runtime.filter, "hum60", sample_rate, 60.0f, 30.0f, 0);
    }
}

void process_processor(ProcessorRuntime& runtime, float* interleaved, int frames, int channels, int sample_rate) {
    if (!runtime.slot.enabled) {
        return;
    }
    runtime.smooth[0] += 0.08f * (runtime.slot.p0 - runtime.smooth[0]);
    runtime.smooth[1] += 0.08f * (runtime.slot.p1 - runtime.smooth[1]);
    runtime.smooth[2] += 0.08f * (runtime.slot.p2 - runtime.smooth[2]);
    runtime.smooth[3] += 0.08f * (runtime.slot.p3 - runtime.smooth[3]);
    const std::string& type = runtime.slot.type;
    if (type == "gain" || type == "input_gain" || type == "output_gain") {
        const float target = db_to_lin(runtime.smooth[0]);
        for (int i = 0; i < frames * channels; ++i) {
            runtime.gain += 0.02f * (target - runtime.gain);
            interleaved[i] *= runtime.gain;
        }
        return;
    }
    if (type == "dc") {
        const float r = 0.995f;
        for (int i = 0; i < frames; ++i) {
            for (int ch = 0; ch < channels; ++ch) {
                float& x1 = runtime.dc_x[ch];
                float& y1 = runtime.dc_y[ch];
                const float x = interleaved[i * channels + ch];
                const float y = x - x1 + r * y1;
                x1 = x;
                y1 = y;
                interleaved[i * channels + ch] = y;
            }
        }
        return;
    }
    if (type == "highpass" || type == "lowpass" || type == "bandpass" || type == "notch" || type == "eq" || type == "hum50" || type == "hum60") {
        if (type != "hum50" && type != "hum60") {
            design_biquad(runtime.filter, type, sample_rate, runtime.smooth[0] > 0 ? runtime.smooth[0] : 1000.0f,
                          runtime.smooth[1] > 0 ? runtime.smooth[1] : 0.707f, runtime.smooth[2]);
        }
        for (int i = 0; i < frames; ++i) {
            for (int ch = 0; ch < channels; ++ch) {
                interleaved[i * channels + ch] = runtime.filter.process(ch, interleaved[i * channels + ch]);
            }
        }
        return;
    }
    if (type == "gate" || type == "compressor" || type == "limiter") {
        const float threshold = db_to_lin(runtime.smooth[0] != 0 ? runtime.smooth[0] : (type == "limiter" ? -1.0f : -24.0f));
        const float ratio = type == "gate" ? 100.0f : std::max(1.0f, runtime.smooth[1] != 0 ? runtime.smooth[1] : (type == "limiter" ? 20.0f : 4.0f));
        const float attack = 0.01f;
        const float release = 0.001f;
        for (int i = 0; i < frames; ++i) {
            float peak = 0;
            for (int ch = 0; ch < channels; ++ch) {
                peak = std::max(peak, std::abs(interleaved[i * channels + ch]));
            }
            runtime.env += (peak > runtime.env ? attack : release) * (peak - runtime.env);
            float gain = 1.0f;
            if (type == "gate") {
                gain = runtime.env < threshold ? 0.05f : 1.0f;
            } else if (runtime.env > threshold) {
                const float over = runtime.env / threshold;
                gain = std::pow(over, (1.0f / ratio) - 1.0f);
            }
            runtime.gain += 0.05f * (gain - runtime.gain);
            for (int ch = 0; ch < channels; ++ch) {
                interleaved[i * channels + ch] *= runtime.gain;
            }
        }
        return;
    }
    if (type == "balance" && channels >= 2) {
        const float bal = std::clamp(runtime.smooth[0], -1.0f, 1.0f);
        const float left = bal > 0 ? 1.0f - bal : 1.0f;
        const float right = bal < 0 ? 1.0f + bal : 1.0f;
        for (int i = 0; i < frames; ++i) {
            interleaved[i * channels] *= left;
            interleaved[i * channels + 1] *= right;
        }
        return;
    }
    if (type == "width" && channels >= 2) {
        const float width = std::clamp(runtime.smooth[0] == 0 ? 1.0f : runtime.smooth[0], 0.0f, 2.0f);
        for (int i = 0; i < frames; ++i) {
            const float mid = 0.5f * (interleaved[i * channels] + interleaved[i * channels + 1]);
            const float side = 0.5f * (interleaved[i * channels] - interleaved[i * channels + 1]) * width;
            interleaved[i * channels] = mid + side;
            interleaved[i * channels + 1] = mid - side;
        }
        return;
    }
    if (type == "mixer" && channels >= 2) {
        const float ll = runtime.smooth[0] == 0 && runtime.smooth[1] == 0 ? 1.0f : runtime.smooth[0];
        const float rr = runtime.smooth[0] == 0 && runtime.smooth[1] == 0 ? 1.0f : runtime.smooth[1];
        const float lr = runtime.smooth[2];
        const float rl = runtime.smooth[3];
        for (int i = 0; i < frames; ++i) {
            const float l = interleaved[i * channels];
            const float r = interleaved[i * channels + 1];
            interleaved[i * channels] = ll * l + lr * r;
            interleaved[i * channels + 1] = rl * l + rr * r;
        }
    }
}

void measure_block(const float* data, int frames, int channels, LiveMeters& meters) {
    if (frames <= 0 || channels <= 0) {
        return;
    }
    double peak = 0, acc = 0, dc = 0;
    int clipped = 0;
    double left = 0, right = 0, corr = 0, ll = 0, rr = 0;
    for (int i = 0; i < frames; ++i) {
        const float l = data[i * channels];
        const float r = channels > 1 ? data[i * channels + 1] : l;
        peak = std::max(peak, static_cast<double>(std::max(std::abs(l), std::abs(r))));
        acc += l * l + (channels > 1 ? r * r : 0);
        dc += l;
        if (std::abs(l) >= 0.999f || std::abs(r) >= 0.999f) {
            ++clipped;
        }
        left += l * l;
        right += r * r;
        corr += l * r;
        ll += l * l;
        rr += r * r;
    }
    const int samples = frames * channels;
    meters.peak = static_cast<float>(peak);
    meters.rms = static_cast<float>(std::sqrt(acc / samples));
    meters.dc = static_cast<float>(std::abs(dc / frames));
    meters.clipped_fraction = static_cast<float>(clipped) / static_cast<float>(frames);
    meters.crest = meters.rms > 1.0e-9f ? meters.peak / meters.rms : 0;
    const float lrms = static_cast<float>(std::sqrt(left / frames));
    const float rrms = static_cast<float>(std::sqrt(right / frames));
    meters.balance = (lrms + rrms) > 1.0e-9f ? (rrms - lrms) / (lrms + rrms) : 0;
    const double denom = std::sqrt(ll * rr);
    meters.phase = denom > 1.0e-12 ? static_cast<float>(corr / denom) : 0;
    meters.true_peak = meters.peak;
    meters.noise_floor_db = lin_to_db(meters.rms);
}

float goertzel_ratio(const float* mono, int n, int sample_rate, float hz) {
    const float w = static_cast<float>(2.0 * kPi * hz / sample_rate);
    const float coeff = 2.0f * std::cos(w);
    float s0 = 0, s1 = 0, s2 = 0;
    double energy = 0;
    for (int i = 0; i < n; ++i) {
        s0 = mono[i] + coeff * s1 - s2;
        s2 = s1;
        s1 = s0;
        energy += static_cast<double>(mono[i]) * mono[i];
    }
    const float power = s1 * s1 + s2 * s2 - coeff * s1 * s2;
    const double tone = static_cast<double>(power) / std::max(1.0, 0.5 * n);
    return energy > 1.0e-12 ? static_cast<float>(std::clamp(tone / energy, 0.0, 1.0)) : 0.0f;
}

}  // namespace

void ParameterManager::set(int index, int param, float value) {
    if (index < 0 || index >= 16 || param < 0 || param >= 4) {
        return;
    }
    values_[index][param].store(value, std::memory_order_relaxed);
}

float ParameterManager::get(int index, int param) const {
    if (index < 0 || index >= 16 || param < 0 || param >= 4) {
        return 0;
    }
    return values_[index][param].load(std::memory_order_relaxed);
}

void LatencyTracker::observe(double callback_ms) {
    const auto n = count_.fetch_add(1, std::memory_order_relaxed);
    samples_[n % 4096] = callback_ms;
    last_.store(callback_ms, std::memory_order_relaxed);
    double prev = max_.load(std::memory_order_relaxed);
    while (callback_ms > prev && !max_.compare_exchange_weak(prev, callback_ms, std::memory_order_relaxed)) {
    }
}

void LatencyTracker::reset() {
    count_.store(0, std::memory_order_relaxed);
    last_.store(0, std::memory_order_relaxed);
    max_.store(0, std::memory_order_relaxed);
}

double LatencyTracker::percentile(double p) const {
    const auto n = std::min<std::uint64_t>(count_.load(std::memory_order_relaxed), 4096);
    if (n == 0) {
        return 0;
    }
    std::vector<double> copy(samples_, samples_ + n);
    std::sort(copy.begin(), copy.end());
    const auto idx = std::min(n - 1, static_cast<std::uint64_t>(p * static_cast<double>(n - 1)));
    return copy[static_cast<std::size_t>(idx)];
}

int processor_latency_samples(const std::string& type) {
    (void)type;
    return 0;
}

struct Graph {
    ProcessorRuntime processors[kMaxProcessors];
    int count = 0;
};

struct RealtimeEngine::Impl {
    StreamConfig config;
    std::atomic<bool> running{false};
    std::atomic<bool> paused{false};
    std::atomic<bool> monitor{true};
    std::atomic<bool> chain_bypass{false};
    std::atomic<bool> before_after{false};
    std::atomic<float> input_gain{1.0f};
    std::atomic<float> output_gain{1.0f};
    std::thread worker;
    std::thread analysis;
    ma_device device{};
    ma_context context{};
    bool device_open = false;
    bool context_ready = false;

    Graph graphs[2];
    std::atomic<int> live_graph{0};
    mutable std::mutex chain_mutex;
    ParameterManager params;
    LatencyTracker latency;

    float work[kMaxSamples] = {};
    float input_copy[kMaxSamples] = {};
    float latest[2][kMaxSamples] = {};
    float latest_in[2][kMaxSamples] = {};
    int latest_frames[2] = {};
    std::atomic<int> latest_index{0};

    float synth_in[kMaxSamples] = {};
    float synth_out[kMaxSamples] = {};

    LiveMeters meters_pub;
    LiveMeters meters_rt;
    mutable std::mutex meters_mutex;
    std::atomic<float> rt_peak{0};
    std::atomic<float> rt_rms{0};
    std::atomic<float> rt_dc{0};
    std::atomic<float> rt_clip{0};
    std::atomic<float> rt_crest{0};
    std::atomic<float> rt_balance{0};
    std::atomic<float> rt_phase{0};
    std::atomic<float> rt_noise{ -240};
    std::atomic<float> rt_silence{0};
    std::atomic<bool> rt_dropout{false};
    std::atomic<double> rt_window{0};
    EngineStats stats;
    std::vector<float> spectrum_bins;
    double synth_phase = 0;
    std::atomic<std::uint64_t> frames_seen{0};
    std::atomic<int> meter_state{0};

    float analysis_hop[kSpectrumSize] = {};
    int analysis_fill = 0;
    double integ_sum = 0;
    std::uint64_t integ_count = 0;
    double short_ring[32] = {};
    int short_fill = 0;
    double momentary_ring[8] = {};
    int momentary_fill = 0;

    RealtimeEngine* owner = nullptr;
};

static void publish_latest(RealtimeEngine::Impl* impl, int frames, int channels) {
    const int next = 1 - impl->latest_index.load(std::memory_order_relaxed);
    const int samples = frames * channels;
    std::copy(impl->work, impl->work + samples, impl->latest[next]);
    std::copy(impl->input_copy, impl->input_copy + samples, impl->latest_in[next]);
    impl->latest_frames[next] = frames;
    impl->latest_index.store(next, std::memory_order_release);
}

static void process_callback_block(RealtimeEngine::Impl* impl, float* output, const float* input, int frames) {
    const int channels = impl->config.channels;
    const int samples = frames * channels;
    const auto t0 = std::chrono::steady_clock::now();
    if (frames <= 0 || frames > kMaxFrames || channels < 1 || channels > kMaxChannels) {
        return;
    }
    if (impl->paused.load(std::memory_order_relaxed)) {
        if (output) {
            std::fill(output, output + samples, 0.0f);
        }
        return;
    }
    const float in_gain = impl->input_gain.load(std::memory_order_relaxed);
    for (int i = 0; i < samples; ++i) {
        const float sample = input ? input[i] * in_gain : 0.0f;
        impl->input_copy[i] = sample;
        impl->work[i] = sample;
    }
    const int graph_index = impl->live_graph.load(std::memory_order_acquire);
    Graph& graph = impl->graphs[graph_index];
    if (!impl->chain_bypass.load(std::memory_order_relaxed)) {
        for (int i = 0; i < graph.count; ++i) {
            process_processor(graph.processors[i], impl->work, frames, channels, impl->config.sample_rate);
        }
    }
    const float out_gain = impl->output_gain.load(std::memory_order_relaxed);
    const bool emit = impl->monitor.load(std::memory_order_relaxed);
    const bool dry = impl->before_after.load(std::memory_order_relaxed);
    for (int i = 0; i < samples; ++i) {
        impl->work[i] *= out_gain;
        if (output) {
            output[i] = emit ? (dry ? impl->input_copy[i] : impl->work[i]) : 0.0f;
        }
    }
    const auto wrote_a = impl->owner->analysis_ring().write(impl->work, static_cast<std::size_t>(samples));
    const auto wrote_r = impl->owner->record_ring().write(impl->work, static_cast<std::size_t>(samples));
    if (wrote_a < static_cast<std::size_t>(samples) || wrote_r < static_cast<std::size_t>(samples)) {
        impl->stats.dropped_frames += static_cast<std::uint64_t>(frames);
        impl->stats.overruns += 1;
    }

    measure_block(impl->work, frames, channels, impl->meters_rt);
    impl->frames_seen.fetch_add(static_cast<std::uint64_t>(frames), std::memory_order_relaxed);
    const double window_s = static_cast<double>(impl->frames_seen.load(std::memory_order_relaxed)) / impl->config.sample_rate;
    float silence = impl->rt_silence.load(std::memory_order_relaxed);
    if (impl->meters_rt.rms < 0.0015f) {
        silence += static_cast<float>(frames) / impl->config.sample_rate;
    } else {
        silence = 0;
    }
    impl->rt_peak.store(impl->meters_rt.peak, std::memory_order_relaxed);
    impl->rt_rms.store(impl->meters_rt.rms, std::memory_order_relaxed);
    impl->rt_dc.store(impl->meters_rt.dc, std::memory_order_relaxed);
    impl->rt_clip.store(impl->meters_rt.clipped_fraction, std::memory_order_relaxed);
    impl->rt_crest.store(impl->meters_rt.crest, std::memory_order_relaxed);
    impl->rt_balance.store(impl->meters_rt.balance, std::memory_order_relaxed);
    impl->rt_phase.store(impl->meters_rt.phase, std::memory_order_relaxed);
    impl->rt_noise.store(impl->meters_rt.noise_floor_db, std::memory_order_relaxed);
    impl->rt_silence.store(silence, std::memory_order_relaxed);
    impl->rt_dropout.store(input == nullptr, std::memory_order_relaxed);
    impl->rt_window.store(window_s, std::memory_order_relaxed);
    publish_latest(impl, frames, channels);

    const auto t1 = std::chrono::steady_clock::now();
    const double ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
    impl->latency.observe(ms);
    impl->stats.callback_ms = ms;
    impl->stats.dsp_ms = ms;
    impl->stats.callbacks += 1;
}

static void ma_callback(ma_device* device, void* output, const void* input, ma_uint32 frame_count) {
    auto* impl = static_cast<RealtimeEngine::Impl*>(device->pUserData);
    auto* out = static_cast<float*>(output);
    const auto* in = static_cast<const float*>(input);
    const int frames = static_cast<int>(std::min<ma_uint32>(frame_count, kMaxFrames));
    if (!in) {
        impl->stats.underruns += 1;
    }
    process_callback_block(impl, out, in, frames);
}

static void analysis_loop(RealtimeEngine::Impl* impl) {
    std::vector<float> chunk(static_cast<std::size_t>(kMaxSamples));
    while (impl->running.load(std::memory_order_relaxed) || impl->owner->analysis_ring().size() > 0) {
        const auto n = impl->owner->analysis_ring().read(chunk.data(), chunk.size());
        if (n == 0) {
            std::this_thread::sleep_for(std::chrono::milliseconds(4));
            continue;
        }
        const int channels = std::max(1, impl->config.channels);
        const int frames = static_cast<int>(n) / channels;
        for (int i = 0; i < frames; ++i) {
            impl->analysis_hop[impl->analysis_fill++] = chunk[static_cast<std::size_t>(i * channels)];
            if (impl->analysis_fill < kSpectrumSize) {
                continue;
            }
            impl->analysis_fill = 0;
            std::vector<double> frame(kSpectrumSize);
            auto window = make_window(WindowType::Hann, kSpectrumSize);
            double hop_energy = 0;
            float hop_peak = 0;
            for (int k = 0; k < kSpectrumSize; ++k) {
                frame[static_cast<std::size_t>(k)] = impl->analysis_hop[k] * window[static_cast<std::size_t>(k)];
                hop_energy += static_cast<double>(impl->analysis_hop[k]) * impl->analysis_hop[k];
                hop_peak = std::max(hop_peak, std::abs(impl->analysis_hop[k]));
            }
            auto spec = rfft(frame);
            auto mag = magnitude(spec);
            {
                std::lock_guard<std::mutex> lock(impl->meters_mutex);
                impl->spectrum_bins.assign(mag.begin(), mag.end());
            }
            const float hum50 = goertzel_ratio(impl->analysis_hop, kSpectrumSize, impl->config.sample_rate, 50.0f);
            const float hum60 = goertzel_ratio(impl->analysis_hop, kSpectrumSize, impl->config.sample_rate, 60.0f);
            const double hop_rms = std::sqrt(hop_energy / kSpectrumSize);
            impl->momentary_ring[impl->momentary_fill % 8] = hop_rms * hop_rms;
            impl->momentary_fill += 1;
            impl->short_ring[impl->short_fill % 32] = hop_rms * hop_rms;
            impl->short_fill += 1;
            impl->integ_sum += hop_rms * hop_rms;
            impl->integ_count += 1;
            const double window_s = static_cast<double>(impl->frames_seen.load()) / std::max(1, impl->config.sample_rate);
            std::lock_guard<std::mutex> lock(impl->meters_mutex);
            impl->meters_pub.hum_ratio_50 = hum50;
            impl->meters_pub.hum_ratio_60 = hum60;
            impl->meters_pub.true_peak = std::max(impl->meters_pub.true_peak, hop_peak);
            impl->meters_pub.window_s = window_s;
            if (window_s >= 0.4 && impl->momentary_fill >= 4) {
                double sum = 0;
                const int count = std::min(impl->momentary_fill, 8);
                for (int i = 0; i < count; ++i) {
                    sum += impl->momentary_ring[i];
                }
                impl->meters_pub.momentary_lufs = -0.691f + 10.0f * std::log10(std::max(static_cast<float>(sum / count), 1.0e-12f));
                impl->meters_pub.momentary_ready = true;
                impl->meters_pub.state = "measuring";
            } else {
                impl->meters_pub.momentary_ready = false;
                impl->meters_pub.state = "collecting";
            }
            if (window_s >= 3.0 && impl->short_fill >= 16) {
                double sum = 0;
                const int count = std::min(impl->short_fill, 32);
                for (int i = 0; i < count; ++i) {
                    sum += impl->short_ring[i];
                }
                impl->meters_pub.short_term_lufs = -0.691f + 10.0f * std::log10(std::max(static_cast<float>(sum / count), 1.0e-12f));
                impl->meters_pub.short_term_ready = true;
            }
            if (window_s >= 1.0 && impl->integ_count > 0) {
                impl->meters_pub.integrated_lufs = -0.691f + 10.0f * std::log10(std::max(static_cast<float>(impl->integ_sum / impl->integ_count), 1.0e-12f));
                impl->meters_pub.integrated_ready = impl->running.load() ? false : true;
                if (impl->running.load()) {
                    impl->meters_pub.integrated_ready = window_s >= 1.0;
                    impl->meters_pub.state = "measuring";
                }
            }
        }
    }
}

static void synthetic_loop(RealtimeEngine::Impl* impl) {
    const int frames = impl->config.buffer_frames;
    const int channels = impl->config.channels;
    const double step = 2.0 * kPi * impl->config.synthetic_hz / impl->config.sample_rate;
    const auto period = std::chrono::duration<double>(static_cast<double>(frames) / impl->config.sample_rate);
    while (impl->running.load(std::memory_order_relaxed)) {
        const auto t0 = std::chrono::steady_clock::now();
        for (int i = 0; i < frames; ++i) {
            const float sample = 0.2f * static_cast<float>(std::sin(impl->synth_phase));
            impl->synth_phase += step;
            for (int ch = 0; ch < channels; ++ch) {
                impl->synth_in[i * channels + ch] = sample;
            }
        }
        process_callback_block(impl, impl->synth_out, impl->synth_in, frames);
        const auto elapsed = std::chrono::steady_clock::now() - t0;
        if (elapsed < period) {
            std::this_thread::sleep_for(period - elapsed);
        } else {
            impl->stats.overruns += 1;
        }
    }
}

static void fill_device_caps(DeviceInfo& item, const ma_device_info& info) {
    item.max_channels = 2;
    bool any_rate = false;
    for (ma_uint32 i = 0; i < info.nativeDataFormatCount; ++i) {
        const auto& fmt = info.nativeDataFormats[i];
        if (fmt.channels > 0) {
            item.max_channels = std::max(item.max_channels, static_cast<int>(fmt.channels));
        }
        if (fmt.sampleRate == 0) {
            any_rate = true;
        } else {
            item.sample_rates.push_back(static_cast<int>(fmt.sampleRate));
        }
    }
    if (item.sample_rates.empty() || any_rate) {
        item.sample_rates = {44100, 48000, 96000};
    }
    item.buffer_sizes = {64, 128, 256, 512, 1024};
}

DeviceList list_devices() {
    DeviceList list;
    ma_context context;
    const ma_result init = ma_context_init(nullptr, 0, nullptr, &context);
    if (init != MA_SUCCESS) {
        list.backend_available = false;
        list.error = std::string("miniaudio context init failed: ") + ma_result_description(init);
        return list;
    }
    ma_device_info* playback = nullptr;
    ma_device_info* capture = nullptr;
    ma_uint32 playback_count = 0;
    ma_uint32 capture_count = 0;
    const ma_result got = ma_context_get_devices(&context, &playback, &playback_count, &capture, &capture_count);
    if (got != MA_SUCCESS) {
        list.backend_available = false;
        list.error = std::string("device enumeration failed: ") + ma_result_description(got);
        ma_context_uninit(&context);
        return list;
    }
    list.backend_available = true;
    list.host_api = ma_get_backend_name(context.backend);
    list.loopback_supported = ma_context_is_loopback_supported(&context) == MA_TRUE;
    auto convert = [&](const ma_device_info& info, bool input) {
        DeviceInfo item;
        item.id = device_id_string(context.backend, info.id, info.name);
        item.name = info.name;
        item.host_api = list.host_api;
        item.is_input = input;
        item.is_output = !input;
        item.is_default = info.isDefault;
        item.loopback = false;
        fill_device_caps(item, info);
        return item;
    };
    for (ma_uint32 i = 0; i < capture_count; ++i) {
        auto item = convert(capture[i], true);
        if (is_null_device(item.name)) {
            continue;
        }
        list.inputs.push_back(item);
    }
    for (ma_uint32 i = 0; i < playback_count; ++i) {
        auto item = convert(playback[i], false);
        if (is_null_device(item.name)) {
            continue;
        }
        if (list.loopback_supported) {
            item.loopback = true;
        }
        list.outputs.push_back(item);
    }
    ma_context_uninit(&context);
    return list;
}

static const ma_device_id* find_device_id(ma_device_info* infos, ma_uint32 count, ma_backend backend, const std::string& want) {
    if (want.empty()) {
        return nullptr;
    }
    for (ma_uint32 i = 0; i < count; ++i) {
        const std::string id = device_id_string(backend, infos[i].id, infos[i].name);
        if (id == want || want == infos[i].name) {
            return &infos[i].id;
        }
    }
    return nullptr;
}

ProbeResult probe_device_ex(const StreamConfig& config) {
    ProbeResult result;
    result.sample_rate = config.sample_rate;
    result.buffer_frames = config.buffer_frames;
    result.channels = config.channels;
    if (config.synthetic) {
        result.ok = true;
        result.supported_rates = {44100, 48000, 96000};
        result.supported_buffers = {64, 128, 256, 512, 1024};
        return result;
    }
    const DeviceList devices = list_devices();
    if (!devices.backend_available) {
        result.error = devices.error.empty() ? "audio backend is unavailable" : devices.error;
        return result;
    }
    if (devices.inputs.empty() && devices.outputs.empty()) {
        result.error = "no real audio device is available";
        return result;
    }
    if (config.loopback && !devices.loopback_supported) {
        result.error = "loopback is not supported by the active host API";
        return result;
    }
    const int rates[] = {44100, 48000, 96000};
    const int buffers[] = {64, 128, 256, 512, 1024};
    for (int rate : rates) {
        StreamConfig trial = config;
        trial.sample_rate = rate;
        ma_device_config device_config = ma_device_config_init(config.output_id.empty() ? ma_device_type_capture : ma_device_type_duplex);
        if (config.loopback) {
            device_config = ma_device_config_init(ma_device_type_loopback);
        }
        device_config.capture.format = ma_format_f32;
        device_config.playback.format = ma_format_f32;
        device_config.capture.channels = static_cast<ma_uint32>(config.channels);
        device_config.playback.channels = static_cast<ma_uint32>(config.channels);
        device_config.sampleRate = static_cast<ma_uint32>(rate);
        device_config.periodSizeInFrames = static_cast<ma_uint32>(config.buffer_frames);
        ma_device device;
        if (ma_device_init(nullptr, &device_config, &device) == MA_SUCCESS) {
            result.supported_rates.push_back(rate);
            ma_device_uninit(&device);
        }
    }
    for (int frames : buffers) {
        ma_device_config device_config = ma_device_config_init(config.output_id.empty() ? ma_device_type_capture : ma_device_type_duplex);
        if (config.loopback) {
            device_config = ma_device_config_init(ma_device_type_loopback);
        }
        device_config.capture.format = ma_format_f32;
        device_config.playback.format = ma_format_f32;
        device_config.capture.channels = static_cast<ma_uint32>(config.channels);
        device_config.playback.channels = static_cast<ma_uint32>(config.channels);
        device_config.sampleRate = static_cast<ma_uint32>(config.sample_rate);
        device_config.periodSizeInFrames = static_cast<ma_uint32>(frames);
        ma_device device;
        if (ma_device_init(nullptr, &device_config, &device) == MA_SUCCESS) {
            result.supported_buffers.push_back(frames);
            ma_device_uninit(&device);
        }
    }
    ma_device_config device_config = ma_device_config_init(config.output_id.empty() ? ma_device_type_capture : ma_device_type_duplex);
    if (config.loopback) {
        device_config = ma_device_config_init(ma_device_type_loopback);
    }
    device_config.capture.format = ma_format_f32;
    device_config.playback.format = ma_format_f32;
    device_config.capture.channels = static_cast<ma_uint32>(config.channels);
    device_config.playback.channels = static_cast<ma_uint32>(config.channels);
    device_config.sampleRate = static_cast<ma_uint32>(config.sample_rate);
    device_config.periodSizeInFrames = static_cast<ma_uint32>(config.buffer_frames);
    ma_device device;
    const ma_result opened = ma_device_init(nullptr, &device_config, &device);
    if (opened != MA_SUCCESS) {
        result.error = std::string("device open failed: ") + ma_result_description(opened);
        return result;
    }
    result.ok = true;
    result.sample_rate = static_cast<int>(device.sampleRate);
    result.buffer_frames = static_cast<int>(device.capture.internalPeriodSizeInFrames ? device.capture.internalPeriodSizeInFrames : device.playback.internalPeriodSizeInFrames);
    ma_device_uninit(&device);
    return result;
}

std::string probe_device(const StreamConfig& config) {
    const auto result = probe_device_ex(config);
    return result.ok ? std::string() : result.error;
}

RealtimeEngine::RealtimeEngine()
    : impl_(new Impl()), analysis_ring_(48000 * 2), record_ring_(48000 * 2) {
    impl_->owner = this;
}

RealtimeEngine::~RealtimeEngine() {
    stop();
    delete impl_;
}

std::string RealtimeEngine::start(const StreamConfig& config) {
    stop();
    if (config.sample_rate != 44100 && config.sample_rate != 48000 && config.sample_rate != 96000) {
        return "sample rate must be 44100, 48000, or 96000";
    }
    if (config.buffer_frames != 64 && config.buffer_frames != 128 && config.buffer_frames != 256 && config.buffer_frames != 512 && config.buffer_frames != 1024) {
        return "buffer size must be 64, 128, 256, 512, or 1024";
    }
    if (config.channels < 1 || config.channels > 2) {
        return "channels must be 1 or 2";
    }
    impl_->config = config;
    impl_->latency.reset();
    impl_->frames_seen.store(0);
    impl_->analysis_fill = 0;
    impl_->integ_sum = 0;
    impl_->integ_count = 0;
    impl_->short_fill = 0;
    impl_->momentary_fill = 0;
    impl_->meters_pub = LiveMeters{};
    impl_->meters_rt = LiveMeters{};
    impl_->rt_peak.store(0);
    impl_->rt_rms.store(0);
    impl_->rt_dc.store(0);
    impl_->rt_clip.store(0);
    impl_->rt_silence.store(0);
    impl_->rt_window.store(0);
    impl_->rt_dropout.store(false);
    impl_->stats = EngineStats{};
    impl_->stats.sample_rate = config.sample_rate;
    impl_->stats.buffer_frames = config.buffer_frames;
    impl_->stats.channels = config.channels;
    impl_->stats.buffer_duration_ms = 1000.0 * config.buffer_frames / config.sample_rate;
    impl_->stats.software_latency_ms = impl_->stats.buffer_duration_ms;
    impl_->stats.algorithm_latency_samples = 0;
    analysis_ring_.reset();
    record_ring_.reset();
    impl_->running.store(true);
    impl_->paused.store(false);

    if (config.synthetic) {
        impl_->stats.state = StreamState::Running;
        impl_->stats.message = "synthetic stream";
        impl_->analysis = std::thread(analysis_loop, impl_);
        impl_->worker = std::thread(synthetic_loop, impl_);
        return {};
    }

    const DeviceList devices = list_devices();
    if (!devices.backend_available) {
        impl_->running.store(false);
        impl_->stats.state = StreamState::Error;
        impl_->stats.message = devices.error.empty() ? "audio backend is unavailable" : devices.error;
        return impl_->stats.message;
    }
    if (devices.inputs.empty() && devices.outputs.empty()) {
        impl_->running.store(false);
        impl_->stats.state = StreamState::Error;
        impl_->stats.message = "no real audio device is available";
        return impl_->stats.message;
    }
    if (config.loopback && !devices.loopback_supported) {
        impl_->running.store(false);
        impl_->stats.state = StreamState::Error;
        impl_->stats.message = "loopback is not supported by the active host API";
        return impl_->stats.message;
    }

    const ma_result ctx = ma_context_init(nullptr, 0, nullptr, &impl_->context);
    if (ctx != MA_SUCCESS) {
        impl_->running.store(false);
        impl_->stats.state = StreamState::Error;
        impl_->stats.message = std::string("miniaudio context init failed: ") + ma_result_description(ctx);
        return impl_->stats.message;
    }
    impl_->context_ready = true;
    ma_device_info* playback = nullptr;
    ma_device_info* capture = nullptr;
    ma_uint32 playback_count = 0;
    ma_uint32 capture_count = 0;
    ma_context_get_devices(&impl_->context, &playback, &playback_count, &capture, &capture_count);

    ma_device_config device_config = ma_device_config_init(ma_device_type_duplex);
    if (config.loopback) {
        device_config = ma_device_config_init(ma_device_type_loopback);
        device_config.capture.pDeviceID = find_device_id(playback, playback_count, impl_->context.backend, config.input_id.empty() ? config.output_id : config.input_id);
    } else if (config.output_id.empty()) {
        device_config = ma_device_config_init(ma_device_type_capture);
        device_config.capture.pDeviceID = find_device_id(capture, capture_count, impl_->context.backend, config.input_id);
    } else {
        device_config.capture.pDeviceID = find_device_id(capture, capture_count, impl_->context.backend, config.input_id);
        device_config.playback.pDeviceID = find_device_id(playback, playback_count, impl_->context.backend, config.output_id);
    }
    device_config.capture.format = ma_format_f32;
    device_config.playback.format = ma_format_f32;
    device_config.capture.channels = static_cast<ma_uint32>(config.channels);
    device_config.playback.channels = static_cast<ma_uint32>(config.channels);
    device_config.sampleRate = static_cast<ma_uint32>(config.sample_rate);
    device_config.periodSizeInFrames = static_cast<ma_uint32>(config.buffer_frames);
    device_config.dataCallback = ma_callback;
    device_config.pUserData = impl_;
    const ma_result opened = ma_device_init(&impl_->context, &device_config, &impl_->device);
    if (opened != MA_SUCCESS) {
        ma_context_uninit(&impl_->context);
        impl_->context_ready = false;
        impl_->running.store(false);
        impl_->stats.state = StreamState::Error;
        impl_->stats.message = std::string("device open failed: ") + ma_result_description(opened);
        return impl_->stats.message;
    }
    const ma_result started = ma_device_start(&impl_->device);
    if (started != MA_SUCCESS) {
        ma_device_uninit(&impl_->device);
        ma_context_uninit(&impl_->context);
        impl_->context_ready = false;
        impl_->running.store(false);
        impl_->stats.state = StreamState::Error;
        impl_->stats.message = std::string("device start failed: ") + ma_result_description(started);
        return impl_->stats.message;
    }
    impl_->device_open = true;
    impl_->stats.state = StreamState::Running;
    impl_->stats.message = "device stream";
    impl_->stats.sample_rate = static_cast<int>(impl_->device.sampleRate);
    impl_->analysis = std::thread(analysis_loop, impl_);
    return {};
}

void RealtimeEngine::pause() {
    impl_->paused.store(true);
    impl_->stats.state = StreamState::Paused;
}

void RealtimeEngine::resume() {
    impl_->paused.store(false);
    if (impl_->running.load()) {
        impl_->stats.state = StreamState::Running;
    }
}

void RealtimeEngine::stop() {
    impl_->running.store(false);
    if (impl_->worker.joinable()) {
        impl_->worker.join();
    }
    if (impl_->analysis.joinable()) {
        impl_->analysis.join();
    }
    if (impl_->device_open) {
        ma_device_uninit(&impl_->device);
        impl_->device_open = false;
    }
    if (impl_->context_ready) {
        ma_context_uninit(&impl_->context);
        impl_->context_ready = false;
    }
    impl_->stats.state = StreamState::Stopped;
    std::lock_guard<std::mutex> lock(impl_->meters_mutex);
    impl_->meters_pub.state = "idle";
    if (impl_->meters_pub.window_s >= 1.0) {
        impl_->meters_pub.integrated_ready = true;
    }
}

void RealtimeEngine::set_chain(const std::vector<ProcessorSlot>& chain) {
    std::lock_guard<std::mutex> lock(impl_->chain_mutex);
    const int next = 1 - impl_->live_graph.load(std::memory_order_relaxed);
    Graph& dst = impl_->graphs[next];
    Graph& src = impl_->graphs[impl_->live_graph.load(std::memory_order_relaxed)];
    dst.count = std::min(static_cast<int>(chain.size()), kMaxProcessors);
    int latency = 0;
    for (int i = 0; i < dst.count; ++i) {
        dst.processors[i] = ProcessorRuntime{};
        dst.processors[i].slot = chain[static_cast<std::size_t>(i)];
        if (i < src.count && src.processors[i].slot.type == dst.processors[i].slot.type) {
            dst.processors[i].filter = src.processors[i].filter;
            dst.processors[i].env = src.processors[i].env;
            dst.processors[i].gain = src.processors[i].gain;
            std::copy(src.processors[i].dc_x, src.processors[i].dc_x + kMaxChannels, dst.processors[i].dc_x);
            std::copy(src.processors[i].dc_y, src.processors[i].dc_y + kMaxChannels, dst.processors[i].dc_y);
        }
        prepare_processor(dst.processors[i], impl_->config.sample_rate > 0 ? impl_->config.sample_rate : 48000);
        impl_->params.set(i, 0, dst.processors[i].slot.p0);
        impl_->params.set(i, 1, dst.processors[i].slot.p1);
        impl_->params.set(i, 2, dst.processors[i].slot.p2);
        impl_->params.set(i, 3, dst.processors[i].slot.p3);
        latency += processor_latency_samples(dst.processors[i].slot.type);
    }
    impl_->stats.algorithm_latency_samples = latency;
    impl_->live_graph.store(next, std::memory_order_release);
}

std::vector<ProcessorSlot> RealtimeEngine::chain() const {
    std::lock_guard<std::mutex> lock(impl_->chain_mutex);
    std::vector<ProcessorSlot> out;
    const Graph& graph = impl_->graphs[impl_->live_graph.load(std::memory_order_acquire)];
    for (int i = 0; i < graph.count; ++i) {
        out.push_back(graph.processors[i].slot);
    }
    return out;
}

void RealtimeEngine::set_chain_bypass(bool bypass) {
    impl_->chain_bypass.store(bypass);
}

void RealtimeEngine::set_processor_enabled(int index, bool enabled) {
    std::lock_guard<std::mutex> lock(impl_->chain_mutex);
    Graph& graph = impl_->graphs[impl_->live_graph.load(std::memory_order_relaxed)];
    if (index >= 0 && index < graph.count) {
        graph.processors[index].slot.enabled = enabled;
    }
}

void RealtimeEngine::set_parameter(int index, int param, float value) {
    impl_->params.set(index, param, value);
    std::lock_guard<std::mutex> lock(impl_->chain_mutex);
    Graph& graph = impl_->graphs[impl_->live_graph.load(std::memory_order_relaxed)];
    if (index < 0 || index >= graph.count) {
        return;
    }
    if (param == 0) graph.processors[index].slot.p0 = value;
    if (param == 1) graph.processors[index].slot.p1 = value;
    if (param == 2) graph.processors[index].slot.p2 = value;
    if (param == 3) graph.processors[index].slot.p3 = value;
}

void RealtimeEngine::set_input_gain_db(float db) {
    impl_->input_gain.store(db_to_lin(db));
}

void RealtimeEngine::set_output_gain_db(float db) {
    impl_->output_gain.store(db_to_lin(db));
}

void RealtimeEngine::set_monitor(bool enabled) {
    impl_->monitor.store(enabled);
}

void RealtimeEngine::set_before_after(bool before) {
    impl_->before_after.store(before);
}

EngineStats RealtimeEngine::stats() const {
    EngineStats out = impl_->stats;
    out.callback_ms = impl_->latency.last();
    out.callback_p50_ms = impl_->latency.percentile(0.50);
    out.callback_p95_ms = impl_->latency.percentile(0.95);
    out.callback_p99_ms = impl_->latency.percentile(0.99);
    out.callback_max_ms = impl_->latency.max_ms();
    out.dsp_ms = out.callback_ms;
    return out;
}

LiveMeters RealtimeEngine::meters() const {
    std::lock_guard<std::mutex> lock(impl_->meters_mutex);
    LiveMeters out = impl_->meters_pub;
    out.peak = impl_->rt_peak.load(std::memory_order_relaxed);
    out.rms = impl_->rt_rms.load(std::memory_order_relaxed);
    out.dc = impl_->rt_dc.load(std::memory_order_relaxed);
    out.clipped_fraction = impl_->rt_clip.load(std::memory_order_relaxed);
    out.crest = impl_->rt_crest.load(std::memory_order_relaxed);
    out.balance = impl_->rt_balance.load(std::memory_order_relaxed);
    out.phase = impl_->rt_phase.load(std::memory_order_relaxed);
    out.noise_floor_db = impl_->rt_noise.load(std::memory_order_relaxed);
    out.silence_s = impl_->rt_silence.load(std::memory_order_relaxed);
    out.dropout = impl_->rt_dropout.load(std::memory_order_relaxed);
    out.window_s = impl_->rt_window.load(std::memory_order_relaxed);
    if (out.state.empty() || out.state == "idle") {
        out.state = out.window_s > 0 ? (out.momentary_ready ? "measuring" : "collecting") : "idle";
    }
    return out;
}

std::vector<float> RealtimeEngine::latest_block() const {
    const int index = impl_->latest_index.load(std::memory_order_acquire);
    const int frames = impl_->latest_frames[index];
    const int channels = std::max(1, impl_->config.channels);
    return std::vector<float>(impl_->latest[index], impl_->latest[index] + frames * channels);
}

std::vector<float> RealtimeEngine::latest_input_block() const {
    const int index = impl_->latest_index.load(std::memory_order_acquire);
    const int frames = impl_->latest_frames[index];
    const int channels = std::max(1, impl_->config.channels);
    return std::vector<float>(impl_->latest_in[index], impl_->latest_in[index] + frames * channels);
}

std::vector<float> RealtimeEngine::spectrum() const {
    std::lock_guard<std::mutex> lock(impl_->meters_mutex);
    if (!impl_->spectrum_bins.empty()) {
        return impl_->spectrum_bins;
    }
    return {};
}

std::vector<float> RealtimeEngine::drain_record(int max_samples) {
    max_samples = std::max(0, max_samples);
    std::vector<float> out(static_cast<std::size_t>(max_samples));
    const auto n = record_ring_.read(out.data(), out.size());
    out.resize(n);
    return out;
}

std::vector<float> RealtimeEngine::drain_analysis(int max_samples) {
    max_samples = std::max(0, max_samples);
    std::vector<float> out(static_cast<std::size_t>(max_samples));
    const auto n = analysis_ring_.read(out.data(), out.size());
    out.resize(n);
    return out;
}

void RealtimeEngine::process_offline_block(const float* input, float* output, int frames) {
    if (!impl_->running.load(std::memory_order_relaxed)) {
        impl_->config.channels = 1;
        if (impl_->config.sample_rate <= 0) {
            impl_->config.sample_rate = 48000;
        }
        impl_->stats.channels = 1;
        impl_->stats.sample_rate = impl_->config.sample_rate;
    }
    impl_->config.channels = std::clamp(impl_->config.channels, 1, kMaxChannels);
    impl_->config.sample_rate = impl_->config.sample_rate > 0 ? impl_->config.sample_rate : 48000;
    frames = std::clamp(frames, 0, kMaxFrames);
    process_callback_block(impl_, output, input, frames);
}

}  // namespace audioqa
