from pathlib import Path

import numpy as np

from audioqa.detect.pipeline import analyze_file, analyze_library
from tests.conftest import sine, write_wav


def _codes(result) -> set[str]:
    return {item.code for item in result.findings}


def test_clean_sfx_passes_core_checks(library, spec):
    path = write_wav(library / "sfx" / "clean.wav", sine(48000, 0.5, amp=0.18), 48000)
    result = analyze_file(path, library, spec)
    codes = _codes(result)
    assert "sample_rate" not in codes
    assert "bit_depth" not in codes
    assert "clipping" not in codes
    assert "channels" not in codes
    assert "silence" not in codes
    assert result.metrics.readable


def test_sample_rate_and_bit_depth(library, spec):
    write_wav(library / "sfx" / "rate.wav", sine(22050, 0.4), 22050)
    write_wav(library / "sfx" / "depth.wav", sine(48000, 0.4), 48000, subtype="PCM_24")
    rate = analyze_file(library / "sfx" / "rate.wav", library, spec)
    depth = analyze_file(library / "sfx" / "depth.wav", library, spec)
    assert "sample_rate" in _codes(rate)
    assert "bit_depth" in _codes(depth)


def test_clipping_and_distortion(library, spec):
    clipped = np.clip(sine(48000, 0.5, amp=0.4) * 4.0, -1.0, 1.0)
    path = write_wav(library / "sfx" / "clip.wav", clipped, 48000)
    result = analyze_file(path, library, spec)
    codes = _codes(result)
    assert "clipping" in codes
    assert "distortion" in codes


def test_hum_and_background_noise(library, spec):
    rate = 48000
    clean = sine(rate, 1.0, amp=0.2)
    t = np.arange(len(clean)) / rate
    hum = clean + 0.15 * np.sin(2 * np.pi * 50 * t)
    write_wav(library / "sfx" / "hum.wav", hum, rate)
    rng = np.random.default_rng(7)
    noisy = clean * 0.15 + rng.normal(0.0, 0.04, size=clean.shape)
    write_wav(library / "sfx" / "noise.wav", noisy, rate)
    hum_result = analyze_file(library / "sfx" / "hum.wav", library, spec)
    noise_result = analyze_file(library / "sfx" / "noise.wav", library, spec)
    assert "hum" in _codes(hum_result)
    assert "background_noise" in _codes(noise_result)


def test_loudness_outlier(library, spec):
    spec = dict(spec)
    spec["loudness"] = dict(spec["loudness"])
    spec["loudness"]["tolerance_lu"] = 3.0
    path = write_wav(library / "sfx" / "quiet.wav", sine(48000, 0.5, amp=0.01), 48000)
    result = analyze_file(path, library, spec)
    assert "loudness" in _codes(result)


def test_loop_seam(library, spec):
    ok = sine(48000, 1.0, freq=440.0, amp=0.18, channels=2)
    bad = ok.copy()
    bad[0] = -0.9
    bad[-1] = 0.9
    write_wav(library / "music" / "loop_ok.wav", ok, 48000)
    write_wav(library / "music" / "loop_bad.wav", bad, 48000)
    ok_result = analyze_file(library / "music" / "loop_ok.wav", library, spec)
    bad_result = analyze_file(library / "music" / "loop_bad.wav", library, spec)
    assert "loop_seam" not in _codes(ok_result)
    assert "loop_seam" in _codes(bad_result)


def test_wrong_channels(library, spec):
    stereo = sine(48000, 0.4, channels=2)
    path = write_wav(library / "sfx" / "stereo.wav", stereo, 48000)
    result = analyze_file(path, library, spec)
    assert "channels" in _codes(result)


def test_silence_padding(library, spec):
    tone = sine(48000, 0.4, amp=0.2)
    padded = np.concatenate([np.zeros(int(0.3 * 48000)), tone, np.zeros(int(0.3 * 48000))])
    path = write_wav(library / "sfx" / "pad.wav", padded, 48000)
    result = analyze_file(path, library, spec)
    assert "silence" in _codes(result)


def test_duplicates_and_library_rate_mismatch(library, spec):
    audio = sine(48000, 0.3, amp=0.18)
    write_wav(library / "sfx" / "a.wav", audio, 48000)
    write_wav(library / "sfx" / "b.wav", audio, 48000)
    write_wav(library / "sfx" / "c.wav", sine(22050, 0.3, amp=0.18), 22050)
    results, library_findings = analyze_library(library, spec, workers=1)
    file_codes = {f.code for item in results for f in item.findings}
    lib_codes = {f.code for f in library_findings}
    assert "duplicate" in file_codes
    assert "sample_rate" in lib_codes


def test_size_limits(library, spec):
    spec = dict(spec)
    spec["size"] = dict(spec["size"])
    spec["size"]["max_file_bytes"] = 1000
    spec["size"]["max_decoded_bytes"] = 1000
    path = write_wav(library / "sfx" / "big.wav", sine(48000, 0.5, amp=0.18), 48000)
    result = analyze_file(path, library, spec)
    codes = _codes(result)
    assert "oversized" in codes
    assert "memory_cost" in codes


def test_spec_format_violation(library, spec):
    path = library / "sfx" / "tone.aiff"
    write_wav(path, sine(48000, 0.3, amp=0.18), 48000)
    result = analyze_file(path, library, spec)
    assert "spec_violation" in _codes(result)


def test_unreadable_file(library, spec):
    path = library / "sfx" / "broken.wav"
    path.write_bytes(b"not audio")
    result = analyze_file(path, library, spec)
    assert "unreadable" in _codes(result)
