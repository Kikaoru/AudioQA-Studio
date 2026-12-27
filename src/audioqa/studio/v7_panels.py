"""V7 studio panels: categories, transport, spectrum, loop tools, profiles."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from audioqa.assets.classify import ASSET_TYPES
from audioqa.loop.analyzer import analyze_loop, render_loop_repair
from audioqa.profiles.manager import export_profile, import_profile, list_presets, load_preset, profile_to_spec
from audioqa.studio.audio import Player, spectrum_curve, waveform_peaks
from audioqa.studio.i18n import t
from audioqa.studio.theme import C_BASE, C_HIGHLIGHT, C_OK


class CategoryPanel(QWidget):
    type_selected = Signal(str)
    classify_requested = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)
        self.list = QListWidget()
        self.apply_btn = QPushButton()
        layout.addWidget(self.list, 1)
        layout.addWidget(self.apply_btn)
        self.list.currentItemChanged.connect(self._emit)
        self.apply_btn.clicked.connect(self._classify)
        self.retranslate()
        self.reload_counts({})

    def retranslate(self) -> None:
        self.apply_btn.setText(t("apply_suggestion"))

    def reload_counts(self, counts: dict[str, int]) -> None:
        current = self.current_type()
        self.list.clear()
        all_item = QListWidgetItem(f"{t('filter_all')} ({sum(counts.values())})")
        all_item.setData(Qt.ItemDataRole.UserRole, "")
        self.list.addItem(all_item)
        for name in ASSET_TYPES:
            item = QListWidgetItem(f"{name} ({counts.get(name, 0)})")
            item.setData(Qt.ItemDataRole.UserRole, name)
            self.list.addItem(item)
        for index in range(self.list.count()):
            if self.list.item(index).data(Qt.ItemDataRole.UserRole) == current:
                self.list.setCurrentRow(index)
                break

    def current_type(self) -> str:
        item = self.list.currentItem()
        if item is None:
            return ""
        return str(item.data(Qt.ItemDataRole.UserRole) or "")

    def _emit(self) -> None:
        self.type_selected.emit(self.current_type())

    def _classify(self) -> None:
        chosen = self.current_type()
        if chosen:
            self.classify_requested.emit(chosen)


class SpectrumView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._curve = None
        self.setMinimumHeight(64)

    def set_curve(self, curve) -> None:
        self._curve = curve
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(C_BASE))
        painter.setPen(QPen(QColor("#8b929c"), 1))
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
        if self._curve is None or len(self._curve) == 0:
            painter.end()
            return
        painter.setPen(QPen(QColor(C_HIGHLIGHT), 1))
        width = max(1, self.width() - 2)
        height = max(1, self.height() - 4)
        last = None
        for index, value in enumerate(self._curve):
            x = 1 + int(index * width / max(len(self._curve), 1))
            y = self.height() - 2 - int(min(1.0, float(value)) * height)
            if last is not None:
                painter.drawLine(last[0], last[1], x, y)
            last = (x, y)
        painter.end()


class TransportBar(QWidget):
    def __init__(self, player: Player) -> None:
        super().__init__()
        self.player = player
        layout = QHBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        self.play_btn = QPushButton()
        self.stop_btn = QPushButton()
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.time = QLabel("0:00 / 0:00")
        layout.addWidget(self.play_btn)
        layout.addWidget(self.stop_btn)
        layout.addWidget(self.slider, 1)
        layout.addWidget(self.time)
        self._path: Path | None = None
        self._timer = QTimer(self)
        self._timer.setInterval(120)
        self._timer.timeout.connect(self._tick)
        self.play_btn.clicked.connect(self._play)
        self.stop_btn.clicked.connect(self._stop)
        self.slider.sliderReleased.connect(self._seek)
        self.retranslate()

    def retranslate(self) -> None:
        self.play_btn.setText(t("play"))
        self.stop_btn.setText(t("stop_play"))

    def set_file(self, path: Path | None) -> None:
        self._path = path

    def _play(self) -> None:
        if self._path is None:
            return
        if self.player.play(self._path):
            self._timer.start()

    def _stop(self) -> None:
        self.player.stop()
        self._timer.stop()
        self.slider.setValue(0)

    def _seek(self) -> None:
        duration = max(1, self.player.duration_ms())
        self.player.set_position_ms(int(self.slider.value() * duration / 1000))

    def _tick(self) -> None:
        duration = self.player.duration_ms()
        position = self.player.position_ms()
        if duration > 0:
            self.slider.setValue(int(position * 1000 / duration))
        self.time.setText(f"{_fmt_ms(position)} / {_fmt_ms(duration)}")
        if duration > 0 and position >= duration:
            self._timer.stop()


class LoopPanel(QWidget):
    def __init__(self, player: Player) -> None:
        super().__init__()
        self.player = player
        self._path: Path | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        form = QFormLayout()
        self.start = QDoubleSpinBox()
        self.end = QDoubleSpinBox()
        self.crossfade = QDoubleSpinBox()
        for box in (self.start, self.end, self.crossfade):
            box.setDecimals(3)
            box.setRange(0.0, 36000.0)
        self.crossfade.setValue(30.0)
        self.crossfade.setSuffix(" ms")
        form.addRow("Start s", self.start)
        form.addRow("End s", self.end)
        form.addRow("Crossfade", self.crossfade)
        buttons = QHBoxLayout()
        self.analyze_btn = QPushButton()
        self.play_btn = QPushButton()
        self.repair_btn = QPushButton()
        buttons.addWidget(self.analyze_btn)
        buttons.addWidget(self.play_btn)
        buttons.addWidget(self.repair_btn)
        self.result = QPlainTextEdit()
        self.result.setReadOnly(True)
        layout.addLayout(form)
        layout.addLayout(buttons)
        layout.addWidget(self.result, 1)
        self.analyze_btn.clicked.connect(self.analyze)
        self.play_btn.clicked.connect(self.play_loop)
        self.repair_btn.clicked.connect(self.export_repair)
        self.retranslate()

    def retranslate(self) -> None:
        self.analyze_btn.setText(t("analyze_loop"))
        self.play_btn.setText(t("play_loop"))
        self.repair_btn.setText(t("export_loop"))

    def set_file(self, path: Path | None) -> None:
        self._path = path
        self.result.clear()

    def analyze(self) -> None:
        if self._path is None:
            return
        data = analyze_loop(
            self._path,
            start_s=self.start.value() or None,
            end_s=self.end.value() or None,
        )
        rec = data["recommended"]
        if self.start.value() == 0 and self.end.value() == 0:
            self.start.setValue(rec["start_s"])
            self.end.setValue(rec["end_s"])
        lines = [
            f"jump={data['amplitude_discontinuity']:.4f} threshold={data['threshold_jump']}",
            f"slope={data['slope_change']:.4f} continuity={data['continuity']:.3f}",
            f"spectrum_difference={data['spectrum_difference']:.4f}",
            f"severity={data['severity']}",
            f"recommended={rec['start_s']:.3f}-{rec['end_s']:.3f}s",
        ]
        self.result.setPlainText("\n".join(lines))

    def play_loop(self) -> None:
        if self._path is None:
            return
        start_ms = int(self.start.value() * 1000)
        end_ms = int(self.end.value() * 1000) if self.end.value() else 0
        if end_ms > start_ms:
            self.player.play_region(self._path, start_ms, end_ms)
        else:
            self.player.play(self._path)

    def export_repair(self) -> None:
        if self._path is None:
            return
        chosen, _ = QFileDialog.getSaveFileName(self, t("export_loop"), "loop_repaired.wav", "WAV (*.wav)")
        if not chosen:
            return
        render_loop_repair(
            self._path,
            Path(chosen),
            start_s=self.start.value() or None,
            end_s=self.end.value() or None,
            crossfade_ms=self.crossfade.value(),
        )
        repaired = analyze_loop(Path(chosen))
        self.result.appendPlainText(
            f"exported {chosen} jump {repaired['amplitude_discontinuity']:.4f}"
        )


class ProfilePanel(QWidget):
    profile_applied = Signal(dict)

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        self.combo = QComboBox()
        for item in list_presets():
            self.combo.addItem(item["name"], item["id"])
        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)
        buttons = QHBoxLayout()
        self.apply_btn = QPushButton()
        self.import_btn = QPushButton()
        self.export_btn = QPushButton()
        buttons.addWidget(self.apply_btn)
        buttons.addWidget(self.import_btn)
        buttons.addWidget(self.export_btn)
        layout.addWidget(self.combo)
        layout.addLayout(buttons)
        layout.addWidget(self.detail, 1)
        self.combo.currentIndexChanged.connect(self._show)
        self.apply_btn.clicked.connect(self._apply)
        self.import_btn.clicked.connect(self._import)
        self.export_btn.clicked.connect(self._export)
        self.retranslate()
        self._show()

    def retranslate(self) -> None:
        self.apply_btn.setText(t("apply_profile"))
        self.import_btn.setText(t("import_profile"))
        self.export_btn.setText(t("export_profile"))

    def _current(self) -> dict:
        return load_preset(str(self.combo.currentData() or "general"))

    def _show(self) -> None:
        profile = self._current()
        rec = profile.get("recommended", {})
        engine = profile.get("engine_requirements") or {}
        lines = [
            profile.get("name", ""),
            profile.get("description", ""),
            "",
            "Recommended settings (not official hard requirements):",
            f"  sample_rate={rec.get('sample_rate')} bit_depth={rec.get('bit_depth')} codec={rec.get('codec')}",
            f"  peak_dbfs={rec.get('peak_dbfs')} lufs_range={rec.get('lufs_range')}",
            f"  max_file_bytes={rec.get('max_file_bytes')} max_duration_s={rec.get('max_duration_s')}",
            "",
            "Engine requirements:",
            f"  {engine.get('source') or 'None documented for this preset.'}",
            f"  {engine.get('notes') or ''}",
        ]
        self.detail.setPlainText("\n".join(lines))

    def _apply(self) -> None:
        self.profile_applied.emit(profile_to_spec(self._current()))

    def _import(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(self, t("import_profile"), "", "JSON (*.json)")
        if not chosen:
            return
        profile = import_profile(chosen)
        self.profile_applied.emit(profile_to_spec(profile))
        self.detail.setPlainText(str(profile.get("name")))

    def _export(self) -> None:
        chosen, _ = QFileDialog.getSaveFileName(self, t("export_profile"), "profile.json", "JSON (*.json)")
        if chosen:
            export_profile(self._current(), chosen)


class MonitorPanel(QWidget):
    def __init__(self, player: Player) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)
        self.wave = _Wave()
        self.spectrum = SpectrumView()
        self.transport = TransportBar(player)
        layout.addWidget(self.wave, 2)
        layout.addWidget(self.spectrum, 1)
        layout.addWidget(self.transport)

    def show_file(self, path: Path | None) -> None:
        self.transport.set_file(path)
        if path is None or not path.exists():
            self.wave.set_peaks(None)
            self.spectrum.set_curve(None)
            return
        try:
            self.wave.set_peaks(waveform_peaks(path))
            self.spectrum.set_curve(spectrum_curve(path))
        except Exception:
            self.wave.set_peaks(None)
            self.spectrum.set_curve(None)


class _Wave(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._peaks = None
        self.setMinimumHeight(72)

    def set_peaks(self, peaks) -> None:
        self._peaks = peaks
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(C_BASE))
        painter.setPen(QPen(QColor("#8b929c"), 1))
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
        mid = self.height() // 2
        painter.drawLine(0, mid, self.width(), mid)
        if self._peaks is None:
            painter.end()
            return
        painter.setPen(QPen(QColor(C_OK), 1))
        width = max(1, self.width() - 2)
        height = max(1, self.height() - 4)
        for index, value in enumerate(self._peaks):
            x = 1 + int(index * width / max(len(self._peaks), 1))
            amp = int(min(1.0, float(value)) * (height // 2))
            painter.drawLine(x, mid - amp, x, mid + amp)
        painter.end()


def _fmt_ms(value: int) -> str:
    seconds = max(0, int(value) // 1000)
    return f"{seconds // 60}:{seconds % 60:02d}"
