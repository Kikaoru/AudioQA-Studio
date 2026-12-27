#include "audioqa/analysis.hpp"
#include "audioqa/fft.hpp"
#include "audioqa/filters.hpp"
#include "audioqa/repair.hpp"
#include "audioqa/resample.hpp"
#include "audioqa/streaming.hpp"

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

    py::register_exception<std::invalid_argument>(m, "AudioQANativeError");
}
