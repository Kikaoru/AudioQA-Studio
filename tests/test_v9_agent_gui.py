import os

import pytest

from audioqa.agent.registry import call_tool, list_tools

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from audioqa.studio.theme import apply_theme
from audioqa.studio.v9_panels import MonitorWorkspace


def test_v9_tools_registered():
    names = {item["name"] for item in list_tools()}
    required = {
        "list_audio_devices",
        "get_stream_status",
        "start_audio_monitor",
        "stop_audio_monitor",
        "get_live_audio_metrics",
        "inspect_audio_alerts",
        "recommend_dsp_parameters",
        "configure_processing_chain",
        "update_processor_parameters",
        "start_recording",
        "stop_recording",
        "validate_processing_result",
        "generate_session_report",
    }
    assert required <= names


def test_start_monitor_requires_confirm():
    with pytest.raises(ValueError):
        call_tool("start_audio_monitor", {"synthetic": True, "confirm": False})


def test_synthetic_monitor_tools():
    started = call_tool("start_audio_monitor", {"synthetic": True, "confirm": True})
    assert started["error"] == ""
    metrics = call_tool("get_live_audio_metrics", {})
    assert "peak" in metrics["meters"]
    call_tool("configure_processing_chain", {"confirm": True, "chain": [{"type": "gain", "p0": -3.0}]})
    call_tool("stop_audio_monitor", {})


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication(["audioqa-v9"])
    apply_theme(app)
    return app


def test_monitor_workspace_starts(qapp):
    panel = MonitorWorkspace()
    panel.start_monitor()
    panel.refresh()
    assert "running" in panel.status.text() or panel.log.toPlainText()
    panel.stop_monitor()


def test_main_window_has_v9_docks(qapp, tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings

    from audioqa.studio.main_window import MainWindow

    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path / "settings"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    window = MainWindow()
    assert window.dock_realtime.objectName() == "dockRealtime"
    assert window.dock_chain.objectName() == "dockChain"
    assert window.dock_recording.objectName() == "dockRecording"
    assert window.dock_agent.objectName() == "dockAgent"
    window.close()
