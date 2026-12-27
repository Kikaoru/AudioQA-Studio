"""Preferences and small utility dialogs."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from audioqa.studio.i18n import t
from audioqa.studio.settings import AppSettings


class PreferencesDialog(QDialog):
    def __init__(self, settings: AppSettings, parent=None) -> None:
        super().__init__(parent)
        self._settings = settings
        self.setModal(True)
        self.resize(420, 280)
        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        general = QWidget()
        general_form = QFormLayout(general)
        self.language = QComboBox()
        self.language.addItem("English", "en")
        self.language.addItem("中文", "zh")
        self.remember = QCheckBox()
        general_form.addRow(t("prefs_language"), self.language)
        general_form.addRow(t("prefs_remember"), self.remember)
        scan = QWidget()
        scan_form = QFormLayout(scan)
        self.workers = QSpinBox()
        self.workers.setRange(1, 32)
        scan_form.addRow(t("prefs_workers"), self.workers)
        self.backend = QComboBox()
        self.backend.addItem("auto", "auto")
        self.backend.addItem("native", "native")
        self.backend.addItem("python", "python")
        scan_form.addRow(t("prefs_backend"), self.backend)
        repair = QWidget()
        repair_form = QFormLayout(repair)
        self.confirm = QCheckBox()
        self.open_compare = QCheckBox()
        repair_form.addRow(t("prefs_confirm_repair"), self.confirm)
        repair_form.addRow(t("prefs_open_compare"), self.open_compare)
        paths = QWidget()
        paths_form = QFormLayout(paths)
        path_row = QHBoxLayout()
        self.output = QLineEdit()
        browse = QPushButton(t("browse"))
        path_row.addWidget(self.output, 1)
        path_row.addWidget(browse)
        paths_form.addRow(t("prefs_output"), path_row)
        self.tabs.addTab(general, t("prefs_general"))
        self.tabs.addTab(scan, t("prefs_scan"))
        self.tabs.addTab(repair, t("prefs_repair"))
        self.tabs.addTab(paths, t("prefs_paths"))
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        layout.addWidget(self.tabs)
        layout.addWidget(buttons)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        browse.clicked.connect(self._browse)
        self._load()
        self.setWindowTitle(t("prefs_title"))
        self._browse_btn = browse
        self._general_form = general_form
        self._scan_form = scan_form
        self._repair_form = repair_form
        self._paths_form = paths_form

    def _load(self) -> None:
        index = self.language.findData(self._settings.language())
        if index >= 0:
            self.language.setCurrentIndex(index)
        self.remember.setChecked(self._settings.remember_library())
        self.workers.setValue(self._settings.workers())
        backend_index = self.backend.findData(self._settings.backend())
        if backend_index >= 0:
            self.backend.setCurrentIndex(backend_index)
        self.confirm.setChecked(self._settings.confirm_repair())
        self.open_compare.setChecked(self._settings.open_compare_after_repair())
        self.output.setText(str(self._settings.output_dir()))

    def apply_to_settings(self) -> None:
        self._settings.set_language(str(self.language.currentData()))
        self._settings.set_remember_library(self.remember.isChecked())
        self._settings.set_workers(self.workers.value())
        self._settings.set_backend(str(self.backend.currentData()))
        self._settings.set_confirm_repair(self.confirm.isChecked())
        self._settings.set_open_compare_after_repair(self.open_compare.isChecked())
        self._settings.set_output_dir(Path(self.output.text().strip() or self._settings.output_dir()))

    def _browse(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, t("output_title"), self.output.text())
        if chosen:
            self.output.setText(chosen)
