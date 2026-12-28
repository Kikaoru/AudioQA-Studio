"""V9 monitor workspace: devices, chain, meters, alerts, recording."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from audioqa.realtime.engine import MonitorSession, list_audio_devices, probe_audio_device
from audioqa.realtime.game import live_game_report, start_game_monitor
from audioqa.studio.i18n import t
from audioqa.studio.theme import C_BASE, C_BORDER, C_ERROR, C_HEADER, C_OK, C_TEXT, C_WARN


class PlotWidget(QWidget):
    def __init__(self, kind: str) -> None:
        super().__init__()
        self.kind = kind
        self.data = np.zeros(0, dtype=np.float32)
        self.extra = np.zeros(0, dtype=np.float32)
        self.history: list[np.ndarray] = []
        self.freeze = False
        self.log_freq = True
        self.peak_hold = 0.0
        self.setMinimumHeight(90)

    def set_data(self, data, extra=None) -> None:
        if self.freeze:
            return
        self.data = np.asarray(data, dtype=np.float32)
        if extra is not None:
            self.extra = np.asarray(extra, dtype=np.float32)
        if self.kind == "waterfall" and self.data.size:
            self.history.append(self.data.copy())
            self.history = self.history[-48:]
        if self.kind == "meter" and self.data.size:
            self.peak_hold = max(self.peak_hold * 0.98, float(np.max(np.abs(self.data))))
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(C_BASE))
        painter.setPen(QPen(QColor(C_BORDER)))
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
        w, h = self.width(), self.height()
        if self.kind == "scope" and self.data.size:
            painter.setPen(QPen(QColor(C_HEADER), 1))
            step = max(1, self.data.size // max(w, 1))
            mid = h / 2
            last = None
            for x in range(w):
                sample = float(self.data[min(self.data.size - 1, x * step)])
                y = mid - sample * (h * 0.45)
                if last is not None:
                    painter.drawLine(last[0], last[1], x, int(y))
                last = (x, int(y))
        elif self.kind == "spectrum" and self.data.size:
            painter.setPen(QPen(QColor(C_OK), 1))
            mags = np.maximum(self.data, 1.0e-9)
            db = 20 * np.log10(mags)
            db = np.clip((db + 80) / 80, 0, 1)
            for x in range(w):
                idx = int((x / max(w - 1, 1)) ** (2.0 if self.log_freq else 1.0) * (db.size - 1))
                bh = int(db[idx] * (h - 4))
                painter.drawLine(x, h - 2, x, h - 2 - bh)
        elif self.kind == "waterfall" and self.history:
            rows = len(self.history)
            for row, spec in enumerate(self.history):
                y = int(row * h / max(rows, 1))
                for x in range(0, w, 2):
                    idx = min(spec.size - 1, int(x * spec.size / max(w, 1)))
                    level = min(1.0, float(spec[idx]) * 8)
                    painter.setPen(QColor(int(40 + 80 * level), int(70 + 90 * level), int(90 + 70 * level)))
                    painter.drawPoint(x, y)
        elif self.kind == "vector" and self.data.size >= 2:
            painter.setPen(QPen(QColor(C_WARN), 1))
            channels = 2 if self.extra.size == 0 else 1
            stereo = self.data.reshape(-1, 2) if self.data.size % 2 == 0 else None
            if stereo is not None:
                for left, right in stereo[:: max(1, len(stereo) // 200)]:
                    x = int((left + 1) * 0.5 * (w - 4)) + 2
                    y = int((1 - (right + 1) * 0.5) * (h - 4)) + 2
                    painter.drawPoint(x, y)
        elif self.kind == "meter":
            peak = float(np.max(np.abs(self.data))) if self.data.size else 0.0
            rms = float(np.sqrt(np.mean(self.data ** 2))) if self.data.size else 0.0
            painter.fillRect(8, 8, int((w - 16) * min(peak, 1.0)), 14, QColor(C_HEADER))
            painter.fillRect(8, 28, int((w - 16) * min(rms, 1.0)), 14, QColor(C_OK))
            painter.fillRect(8, 48, int((w - 16) * min(self.peak_hold, 1.0)), 8, QColor(C_WARN))
            if peak >= 0.999:
                painter.fillRect(w - 18, 8, 10, 48, QColor(C_ERROR))
            painter.setPen(QColor(C_TEXT))
            painter.drawText(8, h - 8, f"peak {peak:.3f}  rms {rms:.3f}  hold {self.peak_hold:.3f}")
        painter.end()


class MonitorWorkspace(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.session = MonitorSession()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        top = QHBoxLayout()
        self.devices = QComboBox()
        self.rate = QComboBox()
        for rate in (44100, 48000, 96000):
            self.rate.addItem(str(rate), rate)
        self.rate.setCurrentText("48000")
        self.buffer = QComboBox()
        for frames in (64, 128, 256, 512, 1024):
            self.buffer.addItem(str(frames), frames)
        self.buffer.setCurrentText("256")
        self.start_btn = QPushButton()
        self.stop_btn = QPushButton()
        self.pause_btn = QPushButton("Pause")
        self.record_btn = QPushButton()
        self.probe_btn = QPushButton("Probe")
        self.game_btn = QPushButton("Game monitor")
        top.addWidget(self.devices, 1)
        top.addWidget(self.rate)
        top.addWidget(self.buffer)
        top.addWidget(self.start_btn)
        top.addWidget(self.pause_btn)
        top.addWidget(self.stop_btn)
        top.addWidget(self.record_btn)
        top.addWidget(self.probe_btn)
        top.addWidget(self.game_btn)
        self.status = QLabel()
        self.meters = QLabel()
        self.scope = PlotWidget("scope")
        self.spectrum = PlotWidget("spectrum")
        self.waterfall = PlotWidget("waterfall")
        self.vector = PlotWidget("vector")
        self.in_meter = PlotWidget("meter")
        self.out_meter = PlotWidget("meter")
        self.chain = QPlainTextEdit()
        self.chain.setPlainText("gain -6\nhum50\nlowpass 8000")
        self.bypass = QCheckBox("Chain bypass")
        self.before = QCheckBox("Before / dry monitor")
        self.freeze = QCheckBox("Freeze")
        self.logf = QCheckBox("Log frequency")
        self.logf.setChecked(True)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        left = QVBoxLayout()
        left.addWidget(QLabel("Processing chain"))
        left.addWidget(self.chain, 1)
        left.addWidget(self.bypass)
        left.addWidget(self.before)
        left.addWidget(self.freeze)
        left.addWidget(self.logf)
        left_w = QWidget()
        left_w.setLayout(left)
        center = QVBoxLayout()
        center.addWidget(self.scope, 1)
        center.addWidget(self.spectrum, 1)
        center.addWidget(self.waterfall, 1)
        center.addWidget(self.vector, 1)
        center_w = QWidget()
        center_w.setLayout(center)
        right = QVBoxLayout()
        right.addWidget(QLabel("Input"))
        right.addWidget(self.in_meter)
        right.addWidget(QLabel("Output"))
        right.addWidget(self.out_meter)
        right.addWidget(self.meters)
        right.addWidget(self.log, 1)
        right_w = QWidget()
        right_w.setLayout(right)
        split = QSplitter()
        split.addWidget(left_w)
        split.addWidget(center_w)
        split.addWidget(right_w)
        split.setStretchFactor(1, 2)
        layout.addLayout(top)
        layout.addWidget(self.status)
        layout.addWidget(split, 1)
        self.start_btn.clicked.connect(self.start_monitor)
        self.stop_btn.clicked.connect(self.stop_monitor)
        self.pause_btn.clicked.connect(self.pause_monitor)
        self.record_btn.clicked.connect(self.toggle_record)
        self.probe_btn.clicked.connect(self.probe_selected)
        self.game_btn.clicked.connect(self.start_game)
        self.bypass.toggled.connect(lambda checked: self.session.engine.set_chain_bypass(bool(checked)))
        self.before.toggled.connect(lambda checked: self.session.engine.set_before_after(bool(checked)))
        self.freeze.toggled.connect(self._set_freeze)
        self.logf.toggled.connect(self._set_log)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(100)
        self._hotplug = QTimer(self)
        self._hotplug.timeout.connect(self.reload_devices)
        self._hotplug.start(3000)
        self._recording = False
        self._paused = False
        self.reload_devices()
        self.retranslate()

    def retranslate(self) -> None:
        self.start_btn.setText(t("monitor_start"))
        self.stop_btn.setText(t("monitor_stop"))
        self.record_btn.setText(t("monitor_record"))

    def _set_freeze(self, enabled: bool) -> None:
        for plot in (self.scope, self.spectrum, self.waterfall, self.vector, self.in_meter, self.out_meter):
            plot.freeze = enabled

    def _set_log(self, enabled: bool) -> None:
        self.spectrum.log_freq = enabled

    def reload_devices(self) -> None:
        current = self.devices.currentData()
        self.devices.blockSignals(True)
        self.devices.clear()
        self.devices.addItem("synthetic", "synthetic")
        info = list_audio_devices()
        if not info["hardware_present"]:
            self.devices.addItem(info.get("error") or "no real audio device", "none")
        for item in info["inputs"]:
            self.devices.addItem(f"in: {item['name']}", item["id"])
        for item in info["outputs"]:
            label = f"out: {item['name']}"
            if item.get("loopback"):
                label += " (loopback capable)"
            self.devices.addItem(label, item["id"])
        if info.get("error"):
            self.log.appendPlainText(info["error"])
        if not info.get("loopback_supported"):
            self.log.appendPlainText("loopback unavailable on this host API")
        index = self.devices.findData(current)
        if index >= 0:
            self.devices.setCurrentIndex(index)
        self.devices.blockSignals(False)

    def probe_selected(self) -> None:
        result = probe_audio_device(
            sample_rate=int(self.rate.currentData()),
            channels=1,
            buffer_frames=int(self.buffer.currentData()),
        )
        if result["ok"]:
            self.log.appendPlainText(
                f"probe ok  rate {result['sample_rate']}  buffer {result['buffer_frames']}  "
                f"supported buffers {result['supported_buffers']}"
            )
        else:
            self.log.appendPlainText(result["error"] or "probe failed")

    def start_monitor(self) -> None:
        source = self.devices.currentData()
        synthetic = source == "synthetic"
        error = self.session.start(
            synthetic=synthetic,
            sample_rate=int(self.rate.currentData()),
            channels=1,
            buffer_frames=int(self.buffer.currentData()),
            input_id="" if synthetic else str(source or ""),
        )
        if error:
            self.log.appendPlainText(error)
            return
        self._apply_chain()
        self.log.appendPlainText("monitor started")

    def start_game(self) -> None:
        result = start_game_monitor(self.session, "synthetic")
        self.log.appendPlainText(result["note"])
        if result["error"]:
            self.log.appendPlainText(result["error"])
            return
        self._apply_chain()
        report = live_game_report(self.session)
        self.log.appendPlainText(f"game monitor {report['status']}")

    def _apply_chain(self) -> None:
        chain = []
        for line in self.chain.toPlainText().splitlines():
            parts = line.split()
            if not parts:
                continue
            item = {"type": parts[0], "enabled": True}
            if len(parts) > 1:
                item["p0"] = float(parts[1])
            chain.append(item)
        self.session.set_chain(chain)

    def pause_monitor(self) -> None:
        if self._paused:
            self.session.resume()
            self._paused = False
            self.log.appendPlainText("monitor resumed")
        else:
            self.session.pause()
            self._paused = True
            self.log.appendPlainText("monitor paused")

    def stop_monitor(self) -> None:
        self.session.stop()
        self._recording = False
        self._paused = False
        self.log.appendPlainText("monitor stopped")

    def toggle_record(self) -> None:
        if self._recording:
            self.session.stop_recording()
            self._recording = False
            self.log.appendPlainText("recording stopped")
            return
        path = Path("runs") / "monitor_session.wav"
        self.session.start_recording(path)
        self._recording = True
        self.log.appendPlainText(f"recording {path}")

    def refresh(self) -> None:
        status = self.session.status()
        meters = status["meters"]
        self.status.setText(
            f"{status['state']}  {status['sample_rate']} Hz  buffer {status['buffer_frames']}  "
            f"callback {status['callback_ms']:.3f} ms  DSP {status['dsp_ms']:.3f} ms  "
            f"buffer duration {status['buffer_duration_ms']:.3f} ms  "
            f"software latency {status['software_latency_ms']:.3f} ms  "
            f"underrun {status['underruns']}  overrun {status['overruns']}"
        )
        loudness = "collecting"
        if meters.get("momentary_ready"):
            loudness = f"{meters.get('momentary_lufs', 0):.1f} LUFS-M"
        if meters.get("short_term_ready"):
            loudness += f"  {meters.get('short_term_lufs', 0):.1f} LUFS-S"
        if meters.get("integrated_ready"):
            loudness += f"  {meters.get('integrated_lufs', 0):.1f} LUFS-I"
        self.meters.setText(
            f"peak {meters['peak']:.4f}  rms {meters['rms']:.4f}  phase {meters['phase']:.3f}  "
            f"hum50 {meters.get('hum_ratio_50', 0):.3f}  window {meters['window_s']:.2f}s  "
            f"{meters['state']}  loudness {loudness}"
        )
        block = np.asarray(self.session.engine.latest_block(), dtype=np.float32)
        incoming = np.asarray(self.session.engine.latest_input_block(), dtype=np.float32)
        spectrum = np.asarray(self.session.engine.spectrum(), dtype=np.float32)
        if block.size:
            self.scope.set_data(block)
            self.out_meter.set_data(block)
            self.vector.set_data(block)
        if incoming.size:
            self.in_meter.set_data(incoming)
        if spectrum.size:
            self.spectrum.set_data(spectrum)
            self.waterfall.set_data(spectrum)
        if status["alerts"]:
            last = status["alerts"][-1]
            line = f"{last['severity']} {last['name']}: {last['message']}"
            if not self.log.toPlainText().endswith(line):
                self.log.appendPlainText(line)


class ChainWorkspace(QWidget):
    def __init__(self, session_owner: MonitorWorkspace) -> None:
        super().__init__()
        self.owner = session_owner
        layout = QVBoxLayout(self)
        self.editor = QPlainTextEdit()
        self.editor.setPlainText(session_owner.chain.toPlainText())
        apply_btn = QPushButton("Apply chain")
        save_btn = QPushButton("Save preset")
        load_btn = QPushButton("Load preset")
        apply_btn.clicked.connect(self.apply)
        save_btn.clicked.connect(self.save)
        load_btn.clicked.connect(self.load)
        layout.addWidget(self.editor, 1)
        row = QHBoxLayout()
        row.addWidget(apply_btn)
        row.addWidget(save_btn)
        row.addWidget(load_btn)
        layout.addLayout(row)

    def apply(self) -> None:
        self.owner.chain.setPlainText(self.editor.toPlainText())
        self.owner._apply_chain()

    def save(self) -> None:
        path = Path("runs") / "chain_preset.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        self.owner.session.save_preset(path)
        self.owner.log.appendPlainText(f"saved {path}")

    def load(self) -> None:
        path = Path("runs") / "chain_preset.json"
        if path.exists():
            chain = self.owner.session.load_preset(path)
            text = "\n".join(f"{item['type']} {item.get('p0', '')}".strip() for item in chain)
            self.editor.setPlainText(text)
            self.owner.chain.setPlainText(text)


class RecordingWorkspace(QWidget):
    def __init__(self, session_owner: MonitorWorkspace) -> None:
        super().__init__()
        self.owner = session_owner
        layout = QVBoxLayout(self)
        self.status = QLabel()
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        pause_btn = QPushButton("Pause recording")
        resume_btn = QPushButton("Resume recording")
        export_btn = QPushButton("Export session")
        pause_btn.clicked.connect(self.owner.session.pause_recording)
        resume_btn.clicked.connect(self.owner.session.resume_recording)
        export_btn.clicked.connect(self.export)
        layout.addWidget(self.status)
        layout.addWidget(pause_btn)
        layout.addWidget(resume_btn)
        layout.addWidget(export_btn)
        layout.addWidget(self.log, 1)
        timer = QTimer(self)
        timer.timeout.connect(self.refresh)
        timer.start(250)
        self._timer = timer

    def refresh(self) -> None:
        status = self.owner.session.status()
        self.status.setText(
            f"recording {status['recording']}  frames {status['record_frames']}  "
            f"duration {status['record_duration_s']:.2f}s  "
            f"size estimate {status['record_size_estimate_bytes']} bytes  "
            f"{status['record_error']}"
        )

    def export(self) -> None:
        path = Path("runs") / "monitor_session.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        self.owner.session.save_session(path)
        self.owner.session.export_alerts(Path("runs") / "monitor_alerts.json")
        self.log.appendPlainText(f"wrote {path}")


class AgentWorkspace(QWidget):
    def __init__(self) -> None:
        super().__init__()
        from audioqa.agent.registry import call_tool, list_tools

        self.call_tool = call_tool
        layout = QVBoxLayout(self)
        self.tools = QPlainTextEdit()
        self.tools.setReadOnly(True)
        self.tools.setPlainText("\n".join(item["name"] for item in list_tools()))
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        devices_btn = QPushButton("List devices")
        metrics_btn = QPushButton("Live metrics")
        devices_btn.clicked.connect(lambda: self._run("list_audio_devices", {}))
        metrics_btn.clicked.connect(lambda: self._run("get_live_audio_metrics", {}))
        layout.addWidget(self.tools, 1)
        row = QHBoxLayout()
        row.addWidget(devices_btn)
        row.addWidget(metrics_btn)
        layout.addLayout(row)
        layout.addWidget(self.output, 1)

    def _run(self, name: str, params: dict) -> None:
        try:
            self.output.setPlainText(str(self.call_tool(name, params)))
        except Exception as exc:
            self.output.setPlainText(str(exc))
