from pathlib import Path

import numpy as np
import soundfile as sf

from audioqa.detect.pipeline import analyze_file
from audioqa.dsp import sha256_file
from audioqa.loop.analyzer import analyze_loop, render_loop_repair, search_zero_crossings
from audioqa.repair.engine import repair_file
from audioqa.repair.planner import preview_plan
from tests.conftest import sine, write_wav


def test_loop_seam_analysis_and_zero_crossings(library, spec):
    ok = sine(48000, 1.0, freq=440.0, amp=0.18, channels=2)
    bad = ok.copy()
    bad[0] = -0.9
    bad[-1] = 0.9
    path = write_wav(library / "music" / "loop_bad.wav", bad, 48000)
    analysis = analyze_loop(path, spec=spec)
    assert analysis["amplitude_discontinuity"] > 0.08
    assert analysis["severity"] == "warning"
    assert analysis["spectrum_difference"] >= 0.0
    zeros = search_zero_crossings(ok, 1, 2000)
    assert zeros
    rec = analysis["recommended"]
    assert rec["end"] > rec["start"]


def test_loop_repair_export_does_not_overwrite(library, spec, tmp_path):
    loop = sine(48000, 1.0, channels=2, amp=0.18)
    loop[0] = -0.9
    loop[-1] = 0.9
    path = write_wav(library / "music" / "loop_bad.wav", loop, 48000)
    before = sha256_file(path)
    output = tmp_path / "fixed" / "loop_bad.wav"
    result = render_loop_repair(path, output, crossfade_ms=30)
    assert sha256_file(path) == before
    assert output.exists()
    after, _ = sf.read(output, always_2d=True)
    jump = float(np.max(np.abs(after[0] - after[-1])))
    assert jump < 0.08
    assert result["after"]["amplitude_discontinuity"] <= result["before"]["amplitude_discontinuity"]


def test_dc_repair_and_preview_plan(library, spec, tmp_path):
    tone = sine(48000, 0.4, amp=0.18) + 0.04
    path = write_wav(library / "sfx" / "dc.wav", tone, 48000)
    result = analyze_file(path, library, spec)
    preview = preview_plan([result], spec)
    assert preview
    assert "remove_dc" in preview[0]["operations"]
    repaired = repair_file(result, library, tmp_path / "out", spec)
    assert repaired.written
    after, _ = sf.read(repaired.output, always_2d=True)
    assert abs(float(np.mean(after))) < abs(float(np.mean(tone)))
    assert (tmp_path / "backup" / "sfx" / "dc.wav").exists()
    assert repaired.after.get("dc_offset") is not None
