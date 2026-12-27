from pathlib import Path

import numpy as np

from audioqa.detect.pipeline import analyze_file, analyze_library
from audioqa.dsp import dc_offset, phase_correlation, true_peak
from audioqa.profiles.manager import export_profile, import_profile, load_preset, profile_to_spec
from tests.conftest import sine, write_wav


def _codes(result) -> set[str]:
    return {item.code for item in result.findings}


def test_dc_offset_is_measured_and_flagged(library, spec):
    tone = sine(48000, 0.4, amp=0.18) + 0.05
    path = write_wav(library / "sfx" / "dc.wav", tone, 48000)
    result = analyze_file(path, library, spec)
    assert result.metrics.dc_offset is not None
    assert result.metrics.dc_offset > 0.02
    assert "dc_offset" in _codes(result)
    measured = [item for item in result.checks if item.code == "dc_offset"]
    assert measured and measured[0].measured is not None
    assert measured[0].severity != "pass"


def test_true_peak_and_rms_are_measured(library, spec):
    path = write_wav(library / "sfx" / "peak.wav", sine(48000, 0.4, amp=0.2), 48000)
    result = analyze_file(path, library, spec)
    assert result.metrics.true_peak is not None
    assert result.metrics.true_peak >= result.metrics.peak - 1e-6
    assert result.metrics.rms is not None
    peak_check = next(item for item in result.checks if item.code == "true_peak")
    assert peak_check.measured is not None
    rms_check = next(item for item in result.checks if item.code == "rms")
    assert rms_check.measured is not None


def test_phase_invert_is_detected(library, spec):
    left = sine(48000, 0.4, amp=0.2)
    stereo = np.column_stack([left, -left])
    path = write_wav(library / "music" / "invert.wav", stereo, 48000)
    result = analyze_file(path, library, spec)
    assert result.metrics.phase_correlation is not None
    assert result.metrics.phase_correlation < -0.9
    assert "phase" in _codes(result)


def test_pass_requires_measurement(library, spec):
    path = write_wav(library / "sfx" / "clean.wav", sine(48000, 0.4, amp=0.18), 48000)
    result = analyze_file(path, library, spec)
    assert result.checks
    for item in result.checks:
        if item.severity == "pass":
            assert item.measured is not None


def test_corrupt_and_duplicate(library, spec):
    audio = sine(48000, 0.3, amp=0.18)
    write_wav(library / "sfx" / "a.wav", audio, 48000)
    write_wav(library / "sfx" / "b.wav", audio, 48000)
    broken = library / "sfx" / "broken.wav"
    broken.write_bytes(b"not audio")
    results, _library = analyze_library(library, spec, workers=1)
    by_name = {item.metrics.relative_path: item for item in results}
    assert "unreadable" in {f.code for f in by_name["sfx/broken.wav"].findings}
    assert any(f.code == "duplicate" for item in results for f in item.findings)


def test_white_noise_and_hum_60(library, spec):
    rate = 48000
    rng = np.random.default_rng(3)
    noise = rng.normal(0.0, 0.05, size=int(rate * 0.6))
    write_wav(library / "sfx" / "white.wav", noise, rate)
    clean = sine(rate, 1.0, amp=0.2)
    t = np.arange(len(clean)) / rate
    hum = clean + 0.15 * np.sin(2 * np.pi * 60 * t)
    write_wav(library / "sfx" / "hum60.wav", hum, rate)
    noise_result = analyze_file(library / "sfx" / "white.wav", library, spec)
    hum_result = analyze_file(library / "sfx" / "hum60.wav", library, spec)
    assert noise_result.metrics.noise_floor_dbfs is not None
    assert 60 in (hum_result.metrics.hum_hz or []) or "hum" in _codes(hum_result)


def test_profile_roundtrip_and_recommended_vs_engine(tmp_path: Path):
    unity = load_preset("unity")
    assert unity["recommended"]["sample_rate"] == 48000
    assert "engine_requirements" in unity
    assert "wav" in unity["engine_requirements"]["allowed_formats"]
    path = export_profile(unity, tmp_path / "unity.json")
    loaded = import_profile(path)
    spec = profile_to_spec(loaded)
    assert spec["sample_rate"] == 48000
    assert "dc_offset" in spec
    general = load_preset("general")
    assert general["kind"] == "recommended"
    assert general["engine_requirements"] == {}


def test_dsp_helpers_on_generated_signals():
    tone = sine(48000, 0.3, amp=0.2).reshape(-1, 1)
    value, _db = dc_offset(tone + 0.01)
    assert value > 0.005
    peak = true_peak(tone)
    assert peak >= 0.19
    stereo = np.column_stack([tone[:, 0], -tone[:, 0]])
    assert phase_correlation(stereo) < -0.9
