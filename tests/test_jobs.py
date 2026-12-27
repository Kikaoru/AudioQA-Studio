from pathlib import Path

from audioqa.dsp import sha256_file
from audioqa.errors import OutputPathError, ScanCancelled
from audioqa.io import ensure_separate_output
from audioqa.jobs import run_job, run_repair_from_results
from audioqa.scan import run_scan
from tests.conftest import sine, write_wav


def test_output_cannot_sit_inside_library(tmp_path: Path):
    library = tmp_path / "lib"
    library.mkdir()
    try:
        ensure_separate_output(library, library / "runs")
        raised = False
    except OutputPathError:
        raised = True
    assert raised


def test_scan_progress_and_report(library, spec, tmp_path):
    write_wav(library / "sfx" / "rate.wav", sine(22050, 0.3, amp=0.18), 22050)
    write_wav(library / "sfx" / "ok.wav", sine(48000, 0.3, amp=0.18), 48000)
    seen = []

    def progress(stage, done, total, name):
        seen.append((stage, done, total, name))

    output = tmp_path / "out"
    outcome = run_job(library, output, spec=spec, workers=1, progress=progress)
    assert outcome.report["file_count"] == 2
    assert (output / "report.json").exists()
    assert seen
    assert seen[-1][1] == seen[-1][2] == 2


def test_cancel_stops_scan(library, spec, tmp_path):
    for index in range(6):
        write_wav(library / "sfx" / f"n{index}.wav", sine(48000, 0.2, amp=0.18), 48000)
    calls = {"n": 0}

    def cancel():
        calls["n"] += 1
        return calls["n"] > 2

    try:
        run_job(library, tmp_path / "out", spec=spec, workers=1, cancel=cancel)
        raised = False
    except ScanCancelled:
        raised = True
    assert raised


def test_repair_selected_leaves_originals(library, spec, tmp_path):
    a = write_wav(library / "sfx" / "rate.wav", sine(22050, 0.3, amp=0.18), 22050)
    b = write_wav(library / "sfx" / "ok.wav", sine(48000, 0.3, amp=0.18), 48000)
    before_a = sha256_file(a)
    before_b = sha256_file(b)
    output = tmp_path / "repair"
    scan = run_job(library, output, spec=spec, workers=1)
    outcome = run_repair_from_results(
        library,
        output,
        scan.results,
        scan.library_findings,
        spec,
        selected={"sfx/rate.wav"},
    )
    written = [item for item in outcome.repairs if item.written]
    skipped = [item for item in outcome.repairs if item.file == "sfx/ok.wav"]
    assert len(written) == 1
    assert written[0].file == "sfx/rate.wav"
    assert skipped and skipped[0].skipped_reason
    assert sha256_file(a) == before_a
    assert sha256_file(b) == before_b
    assert (output / "compare.html").exists()
    assert Path(written[0].output).is_relative_to((output / "repaired").resolve())


def test_run_scan_still_returns_report(library, spec, tmp_path):
    write_wav(library / "sfx" / "rate.wav", sine(22050, 0.3, amp=0.18), 22050)
    report = run_scan(library, tmp_path / "scan", spec=spec, workers=1)
    assert report["file_count"] == 1
    assert report["finding_count"] >= 1
