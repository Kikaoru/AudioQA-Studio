#pragma once

#include "audioqa/audio_buffer.hpp"

#include <utility>
#include <vector>

namespace audioqa {

struct PeakRms {
    double peak = 0.0;
    double rms = 0.0;
};

struct SilenceStats {
    double leading_s = 0.0;
    double trailing_s = 0.0;
    double longest_internal_s = 0.0;
    double silent_fraction = 1.0;
};

struct HumResult {
    std::vector<int> hz;
    double ratio_50 = 0.0;
    double ratio_60 = 0.0;
};

struct LoopSeam {
    double jump = 0.0;
    double continuity = 1.0;
};

struct SpectrumStats {
    double centroid_hz = 0.0;
    double bandwidth_hz = 0.0;
    double noise_floor_db = -240.0;
};

PeakRms peak_rms(const AudioBuffer& buffer);
double dc_offset(const AudioBuffer& buffer);
double clipped_fraction(const AudioBuffer& buffer, double threshold = 0.999);
SilenceStats edge_silence(const AudioBuffer& buffer, int sample_rate, double threshold_rms = 0.0015);
double zero_crossing_rate(const AudioBuffer& buffer);
double crest_factor(const AudioBuffer& buffer);
double dynamic_range_db(const AudioBuffer& buffer, int sample_rate);
double channel_correlation(const AudioBuffer& buffer);
double stereo_balance(const AudioBuffer& buffer);
double phase_correlation(const AudioBuffer& buffer);
SpectrumStats spectrum_stats(const AudioBuffer& buffer, int sample_rate);
HumResult hum_candidates(const AudioBuffer& buffer, int sample_rate, double band_fraction = 0.12);
LoopSeam loop_seam(const AudioBuffer& buffer);
double true_peak(const AudioBuffer& buffer, int oversample = 4);
double integrated_loudness_lufs(const AudioBuffer& buffer, int sample_rate);
double short_term_loudness_lufs(const AudioBuffer& buffer, int sample_rate);
std::vector<double> channel_rms(const AudioBuffer& buffer);
double noise_floor_dbfs(const AudioBuffer& buffer, int sample_rate);
double snr_db(const AudioBuffer& buffer, int sample_rate);

}  // namespace audioqa
