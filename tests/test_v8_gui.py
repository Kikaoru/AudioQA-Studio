import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from audioqa.studio.main_window import MainWindow
from audioqa.studio.theme import apply_theme
from audioqa.studio.v8_panels import BeforeAfterPanel, PerformancePanel


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication(["audioqa-studio-v8"])
    apply_theme(app)
    return app


def test_main_window_has_v8_docks(qapp, tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings

    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path / "settings"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    window = MainWindow()
    assert window.dock_performance.objectName() == "dockPerformance"
    assert window.dock_before_after.objectName() == "dockBeforeAfter"
    assert window.dock_benchmarks.objectName() == "dockBenchmarks"
    assert "DSP:" in window.status_backend.text()
    window.close()


def test_before_after_delta(qapp):
    panel = BeforeAfterPanel()
    panel.show_metrics({"peak": 0.5}, {"peak": 0.25})
    assert panel.table.item(0, 3).text().startswith("-0.25")
    perf = PerformancePanel()
    perf.refresh()
    assert perf.status.text()
