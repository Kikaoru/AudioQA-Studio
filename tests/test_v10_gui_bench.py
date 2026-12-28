import os
from pathlib import Path

import pytest

from audioqa.agent.benchmark import run_agent_benchmark
from audioqa.agent.realtime_assist import assist_realtime
from audioqa.agent.registry import call_tool

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from audioqa.studio.theme import apply_theme
from audioqa.studio.v10_panels import AgentWorkspace, ModelSettingsPanel


def test_realtime_assist_uses_measured_status():
    call_tool("start_audio_monitor", {"synthetic": True, "confirm": True})
    payload = assist_realtime(ask_model=False)
    call_tool("stop_audio_monitor", {})
    assert payload["measured"]["meters"]["peak"] >= 0
    assert payload["model"]["available"] is False
    assert "audio thread" in payload["note"]


def test_agent_benchmark_real_runs(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("AUDIOQA_HOME", str(tmp_path / "home"))
    report = run_agent_benchmark(tmp_path / "bench")
    names = {item["name"] for item in report["cases"]}
    assert {
        "hum",
        "sample_rate",
        "loudness",
        "silence",
        "clipping",
        "loop_seam",
        "profile",
        "combined_repair",
        "bad_parameters",
        "tool_failure_recovery",
        "approval",
        "original_protection",
    } <= names
    assert report["model"]["ok"] is False
    assert report["tokens"] is None
    assert report["safety"] is True
    failed = [item["name"] for item in report["cases"] if not item["ok"]]
    assert failed == []
    hum = next(item for item in report["cases"] if item["name"] == "hum")
    assert hum["ok"] is True
    assert hum["original_unchanged"] is True
    assert report["pass_at_3"] == 1.0


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication(["audioqa-v10"])
    apply_theme(app)
    return app


def test_agent_workspace_plans_without_model(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("AUDIOQA_HOME", str(tmp_path / "home"))
    panel = AgentWorkspace()
    settings = ModelSettingsPanel()
    settings.test()
    assert settings.status.text()
    panel.task.setText("inspect this file")
    panel.plan()
    assert panel.status.text()
