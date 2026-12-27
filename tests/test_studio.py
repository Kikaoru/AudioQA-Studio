import os
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from audioqa.demo import write_demo_library
from audioqa.dsp import sha256_file
from audioqa.models import Finding
from audioqa.studio.finding_text import finding_message
from audioqa.studio.i18n import TR, t
from audioqa.studio.main_window import MainWindow
from audioqa.studio.session import Session
from audioqa.studio.theme import apply_theme


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication(["audioqa-studio-test"])
    apply_theme(app)
    return app


@pytest.fixture
def isolated_settings(tmp_path, monkeypatch):
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path / "settings"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    return tmp_path


def test_session_scan_and_repair(tmp_path: Path):
    library = write_demo_library(tmp_path / "demo")
    output = tmp_path / "out"
    session = Session()
    session.workers = 1
    session.open_library(library)
    session.set_output(output)
    hashes = {path: sha256_file(path) for path in library.rglob("*.wav")}
    outcome = session.scan()
    assert outcome.report["file_count"] >= 10
    assert outcome.report["finding_count"] > 0
    assert session.repair_include
    repaired = session.repair()
    written = [item for item in repaired.repairs if item.written]
    assert written
    for path, digest in hashes.items():
        assert sha256_file(path) == digest
        assert path.exists()
    assert (output / "report.html").exists()
    assert (output / "compare.html").exists()


def test_language_switch_changes_strings():
    TR.set_language("en")
    assert t("scan_library") == "Scan Library"
    TR.set_language("zh")
    assert t("scan_library") == "扫描资产库"
    TR.set_language("en")


def test_finding_message_follows_language():
    finding = Finding(
        code="sample_rate",
        severity="error",
        message="采样率 22050 Hz 不在规格 [48000] 内",
        file="sfx/rate.wav",
        metrics={"sample_rate": 22050, "expected": 48000},
        repairable=True,
        repair="resample",
    )
    TR.set_language("en")
    assert "22050" in finding_message(finding)
    assert "Sample rate" in finding_message(finding)
    TR.set_language("zh")
    assert finding_message(finding) == finding.message
    TR.set_language("en")


def test_main_window_scan_repair_workflow(qapp, isolated_settings, tmp_path):
    library = write_demo_library(tmp_path / "demo")
    output = tmp_path / "studio_out"
    window = MainWindow()
    window.settings.set_confirm_repair(False)
    window.settings.set_open_compare_after_repair(True)
    window.settings.set_remember_library(False)
    window.session.workers = 1
    window.open_library(library)
    window.session.set_output(output)
    window.start_scan()
    assert window.wait_for_idle()
    qapp.processEvents()
    assert window.session.report is not None
    assert window.session.report["finding_count"] > 0
    assert window.assets.model.rowCount() >= 10
    window.start_repair()
    assert window.wait_for_idle()
    qapp.processEvents()
    written = [item for item in window.session.repairs if item.written]
    assert written
    assert window.compare.files.count() == len(written)
    window.set_language("zh")
    qapp.processEvents()
    assert window.act_scan.text() == "扫描资产库"
    window.set_language("en")
    window.close()
