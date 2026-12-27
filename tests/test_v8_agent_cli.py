import os
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from audioqa.agent.registry import call_tool, list_tools
from audioqa.cli import main

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from audioqa.studio.v8_panels import BenchmarkPanel, PerformancePanel


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication(["audioqa-v8"])
    return app


def _write_tone(path: Path, hz: float = 440.0) -> None:
    rate = 48000
    t = np.arange(rate // 4) / rate
    sf.write(path, 0.2 * np.sin(2 * np.pi * hz * t), rate)


def test_tool_registry_has_required_tools():
    names = {item["name"] for item in list_tools()}
    required = {
        "inspect_audio",
        "detect_audio_issues",
        "analyze_spectrum",
        "repair_hum",
        "normalize_loudness",
        "resample_audio",
        "validate_repair",
        "generate_report",
    }
    assert required <= names
    for item in list_tools():
        assert item["input_schema"]["type"] == "object"
        assert item["risk"] in {"low", "high"}


def test_high_risk_requires_confirm(tmp_path):
    source = tmp_path / "hum.wav"
    _write_tone(source, 50)
    try:
        call_tool("repair_hum", {"path": str(source), "output": str(tmp_path / "out.wav"), "hz": 50, "confirm": False})
        raised = False
    except ValueError:
        raised = True
    assert raised


def test_inspect_and_report(tmp_path):
    source = tmp_path / "tone.wav"
    _write_tone(source)
    inspected = call_tool("inspect_audio", {"path": str(source)})
    assert inspected["metrics"]["readable"] is True
    report = tmp_path / "report.json"
    written = call_tool("generate_report", {"path": str(source), "output": str(report)})
    assert Path(written["report"]).exists()


def test_cli_backend(capsys):
    assert main(["backend", "--set", "python"]) == 0
    out = capsys.readouterr().out
    assert "python" in out


def test_cli_tools(capsys):
    assert main(["tools", "--name", "inspect_audio"]) == 0
    out = capsys.readouterr().out
    assert "inspect_audio" in out


def test_studio_panels_offscreen(qapp):
    panel = PerformancePanel()
    panel.refresh()
    bench = BenchmarkPanel()
    bench.reload()
    assert panel.status.text()
    assert qapp is not None
