#include "audioqa/analysis.hpp"
#include "audioqa/fft.hpp"
#include "audioqa/filters.hpp"
#include "audioqa/lockfree_ring.hpp"
#include "audioqa/realtime.hpp"
#include "audioqa/repair.hpp"
#include "audioqa/resample.hpp"
#include "audioqa/streaming.hpp"

#include <chrono>
#include <cmath>
#include <iostream>
#include <stdexcept>
#include <thread>
#include <vector>

using namespace audioqa;

static int g_fails = 0;

#define CHECK(cond)                                                                 \
    do {                                                                            \
        if (!(cond)) {                                                              \
            std::cerr << "CHECK failed: " #cond << " at " << __FILE__ << ":" << __LINE__ << "\n"; \
            ++g_fails;                                                              \
        }                                                                           \
    } while (0)

static AudioBuffer sine(int rate, double seconds, double freq, double amp, int channels = 1) {
    const std::size_t frames = static_cast<std::size_t>(rate * seconds);
    AudioBuffer buffer(channels, frames);
    for (std::size_t i = 0; i < frames; ++i) {
        const double sample = amp * std::sin(2.0 * 3.14159265358979323846 * freq * i / rate);
        for (int ch = 0; ch < channels; ++ch) {
            buffer.at(i, ch) = sample;
        }
    }
    return buffer;
}

int main() {
    auto tone = sine(48000, 0.25, 440.0, 0.5);
    auto pr = peak_rms(tone);
    CHECK(std::abs(pr.peak - 0.5) < 0.01);
    CHECK(pr.rms > 0.3 && pr.rms < 0.4);

    auto dc = tone;
    for (double& sample : dc.storage()) {
        sample += 0.1;
    }
    CHECK(dc_offset(dc) > 0.09);
    auto cleaned = remove_dc(dc);
    CHECK(dc_offset(cleaned) < 1e-9);

    auto spec = rfft(std::vector<double>(tone.storage().begin(), tone.storage().begin() + 4096));
    auto mag = magnitude(spec);
    std::size_t peak_bin = 0;
    for (std::size_t i = 1; i < mag.size(); ++i) {
        if (mag[i] > mag[peak_bin]) {
            peak_bin = i;
        }
    }
    const double freq = peak_bin * 48000.0 / 4096.0;
    CHECK(std::abs(freq - 440.0) < 15.0);

    bool threw = false;
    try {
        design_filter(FilterType::LowPass, 48000, 30000.0);
    } catch (const std::invalid_argument&) {
        threw = true;
    }
    CHECK(threw);

    auto resampled = resample(tone, 48000, 24000, ResampleQuality::Balanced);
    CHECK(resampled.frames() == resampled_frames(tone.frames(), 48000, 24000));

    RingBuffer ring(8);
    double in[4] = {1, 2, 3, 4};
    double out[4] = {};
    CHECK(ring.write(in, 4) == 4);
    CHECK(ring.read(out, 4) == 4);
    CHECK(out[3] == 4);

    AudioBuffer empty(1, 0);
    CHECK(peak_rms(empty).peak == 0.0);

    LockFreeRingBuffer lf(8);
    float in_lf[4] = {0.1f, 0.2f, 0.3f, 0.4f};
    float out_lf[4] = {};
    CHECK(lf.write(in_lf, 4) == 4);
    CHECK(lf.read(out_lf, 4) == 4);
    CHECK(std::abs(out_lf[3] - 0.4f) < 1e-6f);

    auto devices = list_devices();
    CHECK(devices.backend == "miniaudio");

    RealtimeEngine engine;
    StreamConfig cfg;
    cfg.synthetic = true;
    cfg.sample_rate = 48000;
    cfg.channels = 1;
    cfg.buffer_frames = 256;
    CHECK(engine.start(cfg).empty());
    ProcessorSlot gain;
    gain.type = "gain";
    gain.p0 = -6.0f;
    engine.set_chain({gain});
    std::this_thread::sleep_for(std::chrono::milliseconds(80));
    auto meters = engine.meters();
    CHECK(meters.peak > 0.01f);
    engine.stop();

    if (g_fails) {
        std::cerr << g_fails << " checks failed\n";
        return 1;
    }
    std::cout << "audioqa_native_tests passed\n";
    return 0;
}
