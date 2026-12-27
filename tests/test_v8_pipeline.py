import numpy as np
import pytest

from audioqa.dsp.chunked import iter_chunks, peak_rms_chunked, process_chunks
from audioqa.pipeline import OfflinePipeline, PipelineStep


def test_chunk_roundtrip_peak():
    audio = np.linspace(-0.4, 0.4, 10000)
    peak, rms = peak_rms_chunked(audio, 1024)
    assert peak == pytest.approx(0.4, abs=1e-9)
    assert rms > 0
    chunks = list(iter_chunks(audio, 3000))
    assert chunks[0][0] == 0
    rebuilt = process_chunks(audio, 3000, lambda chunk: chunk)
    assert rebuilt.shape[0] == 10000


def test_pipeline_remove_dc_and_history():
    rate = 48000
    audio = 0.2 * np.sin(2 * np.pi * 200 * np.arange(2048) / rate) + 0.1
    pipe = OfflinePipeline()
    pipe.add(PipelineStep("dc", "remove_dc"))
    pipe.add(PipelineStep("skip", "remove_dc", enabled=False))
    out, out_rate = pipe.run(audio, rate)
    assert out_rate == rate
    assert abs(float(np.mean(out))) < 1e-9
    assert [item.status for item in pipe.history] == ["ok", "skipped"]


def test_pipeline_cancel():
    pipe = OfflinePipeline()
    pipe.add(PipelineStep("dc", "remove_dc"))
    with pytest.raises(RuntimeError, match="cancelled"):
        pipe.run(np.zeros(128), 48000, cancel=lambda: True)
