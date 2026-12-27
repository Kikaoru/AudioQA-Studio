import time
from pathlib import Path

from audioqa.detect.pipeline import analyze_library
from tests.conftest import sine, write_wav


def test_scan_one_thousand_generated_files(tmp_path: Path, spec):
    library = tmp_path / "bulk"
    audio = sine(48000, 0.05, amp=0.18)
    count = 1000
    for index in range(count):
        folder = library / ("sfx" if index % 2 == 0 else "music")
        write_wav(folder / f"asset_{index:04d}.wav", audio if index % 2 == 0 else sine(48000, 0.05, amp=0.18, channels=2), 48000)
    started = time.perf_counter()
    results, _findings = analyze_library(library, spec, workers=4)
    elapsed = time.perf_counter() - started
    assert len(results) == count
    assert all(item.metrics.readable for item in results)
    report = tmp_path / "perf.txt"
    report.write_text(
        f"files={count}\nworkers=4\nelapsed_s={elapsed:.3f}\nreadable={sum(1 for item in results if item.metrics.readable)}\n",
        encoding="utf-8",
    )
    # Keep the measurement visible in pytest output without inventing a budget.
    print(f"scanned {count} files in {elapsed:.3f}s with 4 workers")
