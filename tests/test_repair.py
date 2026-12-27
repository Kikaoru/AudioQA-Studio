from pathlib import Path

import numpy as np
import soundfile as sf

from audioqa.detect.pipeline import analyze_file, analyze_library
from audioqa.dsp import hum_candidates, sha256_file
from audioqa.repair.engine import repair_file, repair_library
from audioqa.scan import run_scan
from tests.conftest import sine, write_wav


def test_repair_never_overwrites_original(library, spec, tmp_path):
    path = write_wav(library / "sfx" / "rate.wav", sine(22050, 0.4, amp=0.18), 22050)
    before = sha256_file(path)
    result = analyze_file(path, library, spec)
    out = tmp_path / "out"
    repaired = repair_file(result, library, out, spec)
    assert repaired.written
    assert sha256_file(path) == before
    assert Path(repaired.output).resolve() != path.resolve()
    info = sf.info(repaired.output)
    assert info.samplerate == 48000
    assert Path(repaired.output).is_relative_to(out.resolve())


def test_trim_silence_and_declip(library, spec, tmp_path):
    tone = sine(48000, 0.4, amp=0.25)
    padded = np.concatenate([np.zeros(int(0.35 * 48000)), tone, np.zeros(int(0.35 * 48000))])
    pad_path = write_wav(library / "sfx" / "pad.wav", padded, 48000)
    clipped = np.clip(sine(48000, 0.4, amp=0.4) * 4.0, -1.0, 1.0)
    clip_path = write_wav(library / "sfx" / "clip.wav", clipped, 48000)
    pad_result = repair_file(analyze_file(pad_path, library, spec), library, tmp_path / "out", spec)
    clip_result = repair_file(analyze_file(clip_path, library, spec), library, tmp_path / "out", spec)
    assert pad_result.written
    after_pad, rate = sf.read(pad_result.output, always_2d=True)
    assert after_pad.shape[0] < padded.shape[0]
    assert clip_result.written
    after_clip, _ = sf.read(clip_result.output, always_2d=True)
    assert float(np.mean(np.abs(after_clip) >= 0.999)) < float(np.mean(np.abs(clipped) >= 0.999))


def test_notch_reduces_hum(library, spec, tmp_path):
    rate = 48000
    clean = sine(rate, 1.0, amp=0.2)
    t = np.arange(len(clean)) / rate
    hum = clean + 0.15 * np.sin(2 * np.pi * 50 * t)
    path = write_wav(library / "sfx" / "hum.wav", hum, rate)
    before_ratio = hum_candidates(hum.reshape(-1, 1), rate)[1]["50"]
    repaired = repair_file(analyze_file(path, library, spec), library, tmp_path / "out", spec)
    assert repaired.written
    after, _ = sf.read(repaired.output, always_2d=True)
    after_ratio = hum_candidates(after, rate)[1]["50"]
    assert after_ratio < before_ratio * 0.6


def test_channel_convert_and_loop_repair(library, spec, tmp_path):
    stereo = sine(48000, 0.4, channels=2, amp=0.18)
    stereo_path = write_wav(library / "sfx" / "stereo.wav", stereo, 48000)
    loop = sine(48000, 1.0, channels=2, amp=0.18)
    loop[0] = -0.9
    loop[-1] = 0.9
    loop_path = write_wav(library / "music" / "loop_bad.wav", loop, 48000)
    stereo_fix = repair_file(analyze_file(stereo_path, library, spec), library, tmp_path / "out", spec)
    loop_fix = repair_file(analyze_file(loop_path, library, spec), library, tmp_path / "out", spec)
    assert sf.info(stereo_fix.output).channels == 1
    after_loop, _ = sf.read(loop_fix.output, always_2d=True)
    jump = float(np.max(np.abs(after_loop[0] - after_loop[-1])))
    assert jump < 0.08


def test_duplicates_are_not_deleted(library, spec, tmp_path):
    audio = sine(48000, 0.3, amp=0.18)
    a = write_wav(library / "sfx" / "a.wav", audio, 48000)
    b = write_wav(library / "sfx" / "b.wav", audio, 48000)
    results, _ = analyze_library(library, spec, workers=1)
    repair_library(results, library, tmp_path / "out", spec)
    assert a.exists() and b.exists()


def test_scan_writes_report_and_compare(library, spec, tmp_path):
    write_wav(library / "sfx" / "rate.wav", sine(22050, 0.4, amp=0.18), 22050)
    output = tmp_path / "report"
    report = run_scan(library, output, repair=True, workers=1)
    assert (output / "report.json").exists()
    assert (output / "report.html").exists()
    assert (output / "compare.html").exists()
    assert report["file_count"] == 1
    html = (output / "compare.html").read_text(encoding="utf-8")
    assert "修复前" in html and "修复后" in html
