#include "audioqa/analysis.hpp"
#include "audioqa/fft.hpp"
#include "audioqa/filters.hpp"
#include "audioqa/lockfree_ring.hpp"
#include "audioqa/realtime.hpp"
#include "audioqa/repair.hpp"
#include "audioqa/resample.hpp"
#include "audioqa/streaming.hpp"

#include <algorithm>

#include <pybind11/numpy.h>
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

namespace py = pybind11;
using namespace audioqa;

namespace {

AudioBuffer buffer_from_numpy(py::array_t<double, py::array::c_style | py::array::forcecast> array) {
    auto info = array.request();
    if (info.ndim == 1) {
        return AudioBuffer::from_interleaved(static_cast<double*>(info.ptr), static_cast<std::size_t>(info.shape[0]), 1);
    }
    if (info.ndim == 2) {
        return AudioBuffer::from_interleaved(
            static_cast<double*>(info.ptr),
            static_cast<std::size_t>(info.shape[0]),
            static_cast<int>(info.shape[1]));
    }
    throw std::invalid_argument("audio array must be 1-D or 2-D");
}

py::array_t<double> numpy_from_buffer(const AudioBuffer& buffer) {
    py::array_t<double> array({static_cast<py::ssize_t>(buffer.frames()), static_cast<py::ssize_t>(buffer.channels())});
    auto info = array.request();
    auto* dest = static_cast<double*>(info.ptr);
    std::copy(buffer.storage().begin(), buffer.storage().end(), dest);
    return array;
}

}  // namespace

PYBIND11_MODULE(_native, m) {
    m.doc() = "AudioQA native DSP engine";
    m.attr("backend_name") = "native";

    m.def("peak_rms", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        return peak_rms(buffer);
    });
    m.def("dc_offset", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        return dc_offset(buffer);
    });
    m.def("clipped_fraction", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, double threshold) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        return clipped_fraction(buffer, threshold);
    }, py::arg("audio"), py::arg("threshold") = 0.999);
    m.def("zero_crossing_rate", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        return zero_crossing_rate(buffer);
    });
    m.def("crest_factor", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        return crest_factor(buffer);
    });
    m.def("phase_correlation", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        return phase_correlation(buffer);
    });
    m.def("stereo_balance", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        return stereo_balance(buffer);
    });
    m.def("true_peak", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, int oversample) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        return true_peak(buffer, oversample);
    }, py::arg("audio"), py::arg("oversample") = 4);
    m.def("integrated_loudness_lufs", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, int sample_rate) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        return integrated_loudness_lufs(buffer, sample_rate);
    });
    m.def("short_term_loudness_lufs", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, int sample_rate) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        return short_term_loudness_lufs(buffer, sample_rate);
    });
    m.def("noise_floor_dbfs", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, int sample_rate) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        return noise_floor_dbfs(buffer, sample_rate);
    });
    m.def("loop_seam", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio) {
        auto buffer = buffer_from_numpy(audio);
        LoopSeam seam;
        {
            py::gil_scoped_release release;
            seam = loop_seam(buffer);
        }
        return py::make_tuple(seam.jump, seam.continuity);
    });
    m.def("hum_candidates", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, int sample_rate, double band) {
        auto buffer = buffer_from_numpy(audio);
        HumResult hum;
        {
            py::gil_scoped_release release;
            hum = hum_candidates(buffer, sample_rate, band);
        }
        return py::make_tuple(hum.hz, hum.ratio_50, hum.ratio_60);
    }, py::arg("audio"), py::arg("sample_rate"), py::arg("band_fraction") = 0.12);
    m.def("spectrum_stats", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, int sample_rate) {
        auto buffer = buffer_from_numpy(audio);
        SpectrumStats stats;
        {
            py::gil_scoped_release release;
            stats = spectrum_stats(buffer, sample_rate);
        }
        return py::make_tuple(stats.centroid_hz, stats.bandwidth_hz, stats.noise_floor_db);
    });
    m.def("edge_silence", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, int sample_rate, double threshold) {
        auto buffer = buffer_from_numpy(audio);
        SilenceStats stats;
        {
            py::gil_scoped_release release;
            stats = edge_silence(buffer, sample_rate, threshold);
        }
        return py::make_tuple(stats.leading_s, stats.trailing_s, stats.longest_internal_s, stats.silent_fraction);
    }, py::arg("audio"), py::arg("sample_rate"), py::arg("threshold") = 0.0015);
    m.def("channel_rms", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio) {
        auto buffer = buffer_from_numpy(audio);
        std::vector<double> values;
        {
            py::gil_scoped_release release;
            values = channel_rms(buffer);
        }
        return values;
    });
    m.def("dynamic_range_db", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, int sample_rate) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        return dynamic_range_db(buffer, sample_rate);
    });
    m.def("channel_correlation", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        return channel_correlation(buffer);
    });
    m.def("snr_db", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, int sample_rate) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        return snr_db(buffer, sample_rate);
    });
    m.def("stft_magnitude", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, int fft_size, int hop, const std::string& window) {
        auto buffer = buffer_from_numpy(audio);
        StftResult spec;
        {
            py::gil_scoped_release release;
            spec = stft(buffer, fft_size, hop, parse_window(window));
        }
        py::array_t<double> out({spec.frames, spec.bins});
        if (!spec.magnitude.empty()) {
            std::copy(spec.magnitude.begin(), spec.magnitude.end(), static_cast<double*>(out.request().ptr));
        }
        return out;
    }, py::arg("audio"), py::arg("fft_size") = 1024, py::arg("hop") = 256, py::arg("window") = "hann");
    m.def("apply_gain", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, double gain_db, double peak_ceiling) {
        auto buffer = buffer_from_numpy(audio);
        AudioBuffer out;
        {
            py::gil_scoped_release release;
            out = apply_gain(buffer, gain_db, peak_ceiling);
        }
        return numpy_from_buffer(out);
    }, py::arg("audio"), py::arg("gain_db"), py::arg("peak_ceiling") = 0.99);
    m.def("trim_silence", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, int sample_rate, double threshold) {
        auto buffer = buffer_from_numpy(audio);
        AudioBuffer out;
        {
            py::gil_scoped_release release;
            out = trim_silence(buffer, sample_rate, threshold);
        }
        return numpy_from_buffer(out);
    }, py::arg("audio"), py::arg("sample_rate"), py::arg("threshold") = 0.0015);
    m.def("parametric_eq", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, int sample_rate, double freq, double q, double gain_db) {
        auto buffer = buffer_from_numpy(audio);
        AudioBuffer out;
        {
            py::gil_scoped_release release;
            out = parametric_eq(buffer, sample_rate, freq, q, gain_db);
        }
        return numpy_from_buffer(out);
    });
    m.def("crossfade", [](py::array_t<double, py::array::c_style | py::array::forcecast> a,
                          py::array_t<double, py::array::c_style | py::array::forcecast> b, int fade_frames) {
        auto left = buffer_from_numpy(a);
        auto right = buffer_from_numpy(b);
        AudioBuffer out;
        {
            py::gil_scoped_release release;
            out = crossfade(left, right, fade_frames);
        }
        return numpy_from_buffer(out);
    });
    m.def("rfft_magnitude", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio) {
        auto info = audio.request();
        std::vector<double> input(static_cast<double*>(info.ptr), static_cast<double*>(info.ptr) + info.size);
        py::gil_scoped_release release;
        auto spec = rfft(input);
        py::gil_scoped_acquire acquire;
        auto mag = magnitude(spec);
        py::array_t<double> out(mag.size());
        std::copy(mag.begin(), mag.end(), static_cast<double*>(out.request().ptr));
        return out;
    });
    m.def("apply_filter", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, int sample_rate,
                             const std::string& kind, double freq, double q, double gain_db) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        auto filtered = apply_biquad(buffer, design_filter(parse_filter(kind), sample_rate, freq, q, gain_db));
        py::gil_scoped_acquire acquire;
        return numpy_from_buffer(filtered);
    }, py::arg("audio"), py::arg("sample_rate"), py::arg("kind"), py::arg("freq"), py::arg("q") = 0.707, py::arg("gain_db") = 0.0);
    m.def("resample", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, int source_rate, int target_rate, const std::string& quality) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        auto out = resample(buffer, source_rate, target_rate, parse_quality(quality));
        py::gil_scoped_acquire acquire;
        return numpy_from_buffer(out);
    }, py::arg("audio"), py::arg("source_rate"), py::arg("target_rate"), py::arg("quality") = "balanced");
    m.def("remove_dc", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        auto out = remove_dc(buffer);
        py::gil_scoped_acquire acquire;
        return numpy_from_buffer(out);
    });
    m.def("normalize_peak", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, double target) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        auto out = normalize_peak(buffer, target);
        py::gil_scoped_acquire acquire;
        return numpy_from_buffer(out);
    });
    m.def("normalize_loudness", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, int sample_rate, double target, double peak_dbfs) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        auto out = normalize_loudness(buffer, sample_rate, target, peak_dbfs);
        py::gil_scoped_acquire acquire;
        return numpy_from_buffer(out);
    });
    m.def("fade_in_out", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, int sample_rate, double fade_in_ms, double fade_out_ms) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        auto out = fade_in_out(buffer, sample_rate, fade_in_ms, fade_out_ms);
        py::gil_scoped_acquire acquire;
        return numpy_from_buffer(out);
    });
    m.def("convert_channels", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, int channels) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        auto out = convert_channels(buffer, channels);
        py::gil_scoped_acquire acquire;
        return numpy_from_buffer(out);
    });
    m.def("notch_hum", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, int sample_rate, double hz) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        auto out = notch_hum(buffer, sample_rate, hz);
        py::gil_scoped_acquire acquire;
        return numpy_from_buffer(out);
    });
    m.def("fix_loop_seam", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, int sample_rate, double crossfade_ms) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        auto out = fix_loop_seam(buffer, sample_rate, crossfade_ms);
        py::gil_scoped_acquire acquire;
        return numpy_from_buffer(out);
    });
    m.def("reduce_noise", [](py::array_t<double, py::array::c_style | py::array::forcecast> audio, int sample_rate, double strength) {
        auto buffer = buffer_from_numpy(audio);
        py::gil_scoped_release release;
        auto out = reduce_noise(buffer, sample_rate, strength);
        py::gil_scoped_acquire acquire;
        return numpy_from_buffer(out);
    });
    m.def("ring_buffer_roundtrip", [](std::vector<double> data) {
        RingBuffer ring(data.size() + 1);
        ring.write(data.data(), data.size());
        std::vector<double> out(data.size());
        ring.read(out.data(), out.size());
        return out;
    });

    py::class_<PeakRms>(m, "PeakRms")
        .def_readonly("peak", &PeakRms::peak)
        .def_readonly("rms", &PeakRms::rms);

    py::class_<DeviceInfo>(m, "DeviceInfo")
        .def_readonly("id", &DeviceInfo::id)
        .def_readonly("name", &DeviceInfo::name)
        .def_readonly("host_api", &DeviceInfo::host_api)
        .def_readonly("is_input", &DeviceInfo::is_input)
        .def_readonly("is_output", &DeviceInfo::is_output)
        .def_readonly("is_default", &DeviceInfo::is_default)
        .def_readonly("loopback", &DeviceInfo::loopback)
        .def_readonly("max_channels", &DeviceInfo::max_channels)
        .def_readonly("sample_rates", &DeviceInfo::sample_rates)
        .def_readonly("buffer_sizes", &DeviceInfo::buffer_sizes);
    py::class_<DeviceList>(m, "DeviceList")
        .def_readonly("backend_available", &DeviceList::backend_available)
        .def_readonly("loopback_supported", &DeviceList::loopback_supported)
        .def_readonly("backend", &DeviceList::backend)
        .def_readonly("host_api", &DeviceList::host_api)
        .def_readonly("error", &DeviceList::error)
        .def_readonly("inputs", &DeviceList::inputs)
        .def_readonly("outputs", &DeviceList::outputs);
    py::class_<StreamConfig>(m, "StreamConfig")
        .def(py::init<>())
        .def_readwrite("input_id", &StreamConfig::input_id)
        .def_readwrite("output_id", &StreamConfig::output_id)
        .def_readwrite("sample_rate", &StreamConfig::sample_rate)
        .def_readwrite("channels", &StreamConfig::channels)
        .def_readwrite("buffer_frames", &StreamConfig::buffer_frames)
        .def_readwrite("loopback", &StreamConfig::loopback)
        .def_readwrite("synthetic", &StreamConfig::synthetic)
        .def_readwrite("synthetic_hz", &StreamConfig::synthetic_hz);
    py::class_<LiveMeters>(m, "LiveMeters")
        .def_readonly("peak", &LiveMeters::peak)
        .def_readonly("rms", &LiveMeters::rms)
        .def_readonly("dc", &LiveMeters::dc)
        .def_readonly("clipped_fraction", &LiveMeters::clipped_fraction)
        .def_readonly("crest", &LiveMeters::crest)
        .def_readonly("balance", &LiveMeters::balance)
        .def_readonly("phase", &LiveMeters::phase)
        .def_readonly("noise_floor_db", &LiveMeters::noise_floor_db)
        .def_readonly("hum_ratio_50", &LiveMeters::hum_ratio_50)
        .def_readonly("hum_ratio_60", &LiveMeters::hum_ratio_60)
        .def_readonly("momentary_lufs", &LiveMeters::momentary_lufs)
        .def_readonly("short_term_lufs", &LiveMeters::short_term_lufs)
        .def_readonly("integrated_lufs", &LiveMeters::integrated_lufs)
        .def_readonly("true_peak", &LiveMeters::true_peak)
        .def_readonly("silence_s", &LiveMeters::silence_s)
        .def_readonly("dropout", &LiveMeters::dropout)
        .def_readonly("momentary_ready", &LiveMeters::momentary_ready)
        .def_readonly("short_term_ready", &LiveMeters::short_term_ready)
        .def_readonly("integrated_ready", &LiveMeters::integrated_ready)
        .def_readonly("window_s", &LiveMeters::window_s)
        .def_readonly("state", &LiveMeters::state);
    py::class_<EngineStats>(m, "EngineStats")
        .def_readonly("message", &EngineStats::message)
        .def_readonly("callback_ms", &EngineStats::callback_ms)
        .def_readonly("callback_p50_ms", &EngineStats::callback_p50_ms)
        .def_readonly("callback_p95_ms", &EngineStats::callback_p95_ms)
        .def_readonly("callback_p99_ms", &EngineStats::callback_p99_ms)
        .def_readonly("callback_max_ms", &EngineStats::callback_max_ms)
        .def_readonly("buffer_duration_ms", &EngineStats::buffer_duration_ms)
        .def_readonly("dsp_ms", &EngineStats::dsp_ms)
        .def_readonly("software_latency_ms", &EngineStats::software_latency_ms)
        .def_readonly("algorithm_latency_samples", &EngineStats::algorithm_latency_samples)
        .def_readonly("callbacks", &EngineStats::callbacks)
        .def_readonly("underruns", &EngineStats::underruns)
        .def_readonly("overruns", &EngineStats::overruns)
        .def_readonly("dropped_frames", &EngineStats::dropped_frames)
        .def_readonly("sample_rate", &EngineStats::sample_rate)
        .def_readonly("buffer_frames", &EngineStats::buffer_frames)
        .def_readonly("channels", &EngineStats::channels)
        .def_property_readonly("state", [](const EngineStats& stats) {
            switch (stats.state) {
            case StreamState::Running: return "running";
            case StreamState::Paused: return "paused";
            case StreamState::Error: return "error";
            default: return "stopped";
            }
        });
    py::class_<ProcessorSlot>(m, "ProcessorSlot")
        .def(py::init<>())
        .def_readwrite("type", &ProcessorSlot::type)
        .def_readwrite("enabled", &ProcessorSlot::enabled)
        .def_readwrite("p0", &ProcessorSlot::p0)
        .def_readwrite("p1", &ProcessorSlot::p1)
        .def_readwrite("p2", &ProcessorSlot::p2)
        .def_readwrite("p3", &ProcessorSlot::p3);
    py::class_<RealtimeEngine>(m, "RealtimeEngine")
        .def(py::init<>())
        .def("start", &RealtimeEngine::start)
        .def("pause", &RealtimeEngine::pause)
        .def("resume", &RealtimeEngine::resume)
        .def("stop", &RealtimeEngine::stop)
        .def("set_chain", &RealtimeEngine::set_chain)
        .def("chain", &RealtimeEngine::chain)
        .def("set_chain_bypass", &RealtimeEngine::set_chain_bypass)
        .def("set_processor_enabled", &RealtimeEngine::set_processor_enabled)
        .def("set_parameter", &RealtimeEngine::set_parameter)
        .def("set_input_gain_db", &RealtimeEngine::set_input_gain_db)
        .def("set_output_gain_db", &RealtimeEngine::set_output_gain_db)
        .def("set_monitor", &RealtimeEngine::set_monitor)
        .def("set_before_after", &RealtimeEngine::set_before_after)
        .def("stats", &RealtimeEngine::stats)
        .def("meters", &RealtimeEngine::meters)
        .def("latest_block", &RealtimeEngine::latest_block)
        .def("latest_input_block", &RealtimeEngine::latest_input_block)
        .def("spectrum", &RealtimeEngine::spectrum)
        .def("drain_record", &RealtimeEngine::drain_record)
        .def("drain_analysis", &RealtimeEngine::drain_analysis)
        .def("process_offline_block", [](RealtimeEngine& engine, py::array_t<float, py::array::c_style | py::array::forcecast> input) {
            auto info = input.request();
            std::vector<float> in(static_cast<float*>(info.ptr), static_cast<float*>(info.ptr) + info.size);
            std::vector<float> out(in.size());
            const int channels = std::max(1, engine.stats().channels);
            const int frames = static_cast<int>(in.size()) / channels;
            engine.process_offline_block(in.data(), out.data(), frames);
            py::array_t<float> result(out.size());
            std::copy(out.begin(), out.end(), static_cast<float*>(result.request().ptr));
            return result;
        });
    py::class_<ProbeResult>(m, "ProbeResult")
        .def_readonly("ok", &ProbeResult::ok)
        .def_readonly("error", &ProbeResult::error)
        .def_readonly("sample_rate", &ProbeResult::sample_rate)
        .def_readonly("buffer_frames", &ProbeResult::buffer_frames)
        .def_readonly("channels", &ProbeResult::channels)
        .def_readonly("supported_rates", &ProbeResult::supported_rates)
        .def_readonly("supported_buffers", &ProbeResult::supported_buffers);
    m.def("list_devices", &list_devices);
    m.def("probe_device", &probe_device);
    m.def("probe_device_ex", &probe_device_ex);
    m.def("processor_latency_samples", &processor_latency_samples);
    m.def("lockfree_ring_roundtrip", [](std::vector<float> data) {
        LockFreeRingBuffer ring(data.size() + 2);
        ring.write(data.data(), data.size());
        std::vector<float> out(data.size());
        ring.read(out.data(), out.size());
        return out;
    });

    py::register_exception<std::invalid_argument>(m, "AudioQANativeError");
}
