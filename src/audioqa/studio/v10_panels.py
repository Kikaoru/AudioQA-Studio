"""V10 agent workspace and model settings. Industrial Qt, not a chat page."""
from __future__ import annotations

import ast
from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from audioqa.agent.loop import AgentLoop, load_last_run
from audioqa.agent.memory import delete_memory, edit_memory, load_memory
from audioqa.agent.realtime_assist import assist_realtime
from audioqa.llm.client import test_connection
from audioqa.llm.store import public_settings, save_settings


class ModelSettingsPanel(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QFormLayout(self)
        self.backend = QComboBox()
        for name in ("lmstudio", "deepseek", "openai_compatible", "custom"):
            self.backend.addItem(name, name)
        self.mode = QComboBox()
        self.mode.addItem("local", "local")
        self.mode.addItem("cloud", "cloud")
        self.base_url = QLineEdit()
        self.api_key = QLineEdit()
        self.api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.model = QLineEdit()
        self.temperature = QDoubleSpinBox()
        self.temperature.setRange(0.0, 2.0)
        self.temperature.setSingleStep(0.1)
        self.context = QSpinBox()
        self.context.setRange(256, 128000)
        self.timeout = QDoubleSpinBox()
        self.timeout.setRange(1.0, 300.0)
        self.retry = QSpinBox()
        self.retry.setRange(0, 5)
        self.streaming = QCheckBox("Streaming")
        self.status = QLabel()
        save_btn = QPushButton("Save")
        test_btn = QPushButton("Test connection")
        save_btn.clicked.connect(self.save)
        test_btn.clicked.connect(self.test)
        layout.addRow("Backend", self.backend)
        layout.addRow("Mode", self.mode)
        layout.addRow("Base URL", self.base_url)
        layout.addRow("API key", self.api_key)
        layout.addRow("Model", self.model)
        layout.addRow("Temperature", self.temperature)
        layout.addRow("Context", self.context)
        layout.addRow("Timeout s", self.timeout)
        layout.addRow("Retry", self.retry)
        layout.addRow(self.streaming)
        row = QHBoxLayout()
        row.addWidget(save_btn)
        row.addWidget(test_btn)
        layout.addRow(row)
        layout.addRow(self.status)
        self.reload()

    def reload(self) -> None:
        cfg = public_settings()
        self.backend.setCurrentText(str(cfg.get("backend") or "lmstudio"))
        self.mode.setCurrentText(str(cfg.get("mode") or "local"))
        self.base_url.setText(str(cfg.get("base_url") or ""))
        self.model.setText(str(cfg.get("model") or ""))
        self.temperature.setValue(float(cfg.get("temperature") or 0.2))
        self.context.setValue(int(cfg.get("context") or 4096))
        self.timeout.setValue(float(cfg.get("timeout_s") or 30))
        self.retry.setValue(int(cfg.get("retry") or 2))
        self.streaming.setChecked(bool(cfg.get("streaming")))
        self.status.setText("API key stored" if cfg.get("api_key_set") else "No API key stored")

    def save(self) -> None:
        payload = {
            "backend": self.backend.currentData(),
            "mode": self.mode.currentData(),
            "base_url": self.base_url.text().strip(),
            "model": self.model.text().strip(),
            "temperature": self.temperature.value(),
            "context": self.context.value(),
            "timeout_s": self.timeout.value(),
            "retry": self.retry.value(),
            "streaming": self.streaming.isChecked(),
        }
        if self.api_key.text():
            payload["api_key"] = self.api_key.text()
            self.api_key.clear()
        save_settings(payload)
        self.reload()

    def test(self) -> None:
        result = test_connection()
        if result["ok"]:
            self.status.setText("Connected: " + ", ".join(result.get("models") or []) or "ok")
        else:
            self.status.setText(result.get("error") or "connection failed")


class AgentWorkspace(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.loop = AgentLoop()
        layout = QVBoxLayout(self)
        self.task = QLineEdit()
        self.task.setPlaceholderText("Describe the task, for example: repair 50 Hz hum")
        self.path = QLineEdit()
        browse = QPushButton("File")
        browse.clicked.connect(self._browse)
        run = QPushButton("Plan")
        approve = QPushButton("Approve")
        cancel = QPushButton("Cancel")
        resume = QPushButton("Resume")
        assist = QPushButton("Realtime assist")
        run.clicked.connect(self.plan)
        approve.clicked.connect(self.approve)
        cancel.clicked.connect(self.cancel)
        resume.clicked.connect(self.resume)
        assist.clicked.connect(self.realtime)
        top = QHBoxLayout()
        top.addWidget(self.task, 2)
        top.addWidget(self.path, 1)
        top.addWidget(browse)
        top.addWidget(run)
        top.addWidget(approve)
        top.addWidget(resume)
        top.addWidget(cancel)
        top.addWidget(assist)
        self.status = QLabel("idle")
        self.progress = QLabel("progress: 0/0")
        self.plan_view = QPlainTextEdit()
        self.timeline = QPlainTextEdit()
        self.findings = QPlainTextEdit()
        self.comparison = QPlainTextEdit()
        self.logs = QPlainTextEdit()
        self.history = QPlainTextEdit()
        self.memory = QPlainTextEdit()
        self.tokens = QLabel("tokens: n/a")
        for widget in (self.plan_view, self.timeline, self.findings, self.comparison, self.logs, self.history):
            widget.setReadOnly(True)
        save_mem = QPushButton("Save memory")
        clear_mem = QPushButton("Delete memory")
        save_mem.clicked.connect(self._save_memory)
        clear_mem.clicked.connect(self._clear_memory)
        layout.addLayout(top)
        layout.addWidget(self.status)
        layout.addWidget(self.progress)
        layout.addWidget(QLabel("Plan"))
        layout.addWidget(self.plan_view, 1)
        layout.addWidget(QLabel("Tool timeline"))
        layout.addWidget(self.timeline, 1)
        layout.addWidget(QLabel("Measured findings"))
        layout.addWidget(self.findings, 1)
        layout.addWidget(QLabel("Repair comparison"))
        layout.addWidget(self.comparison, 1)
        layout.addWidget(self.tokens)
        layout.addWidget(QLabel("Logs"))
        layout.addWidget(self.logs, 1)
        layout.addWidget(QLabel("History"))
        layout.addWidget(self.history, 1)
        layout.addWidget(QLabel("Memory"))
        layout.addWidget(self.memory, 1)
        mem_row = QHBoxLayout()
        mem_row.addWidget(save_mem)
        mem_row.addWidget(clear_mem)
        layout.addLayout(mem_row)
        self.settings = ModelSettingsPanel()
        layout.addWidget(self.settings)
        self.refresh_memory()

    def _browse(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(self, "Audio file")
        if path:
            self.path.setText(path)

    def plan(self) -> None:
        snap = self.loop.start(self.task.text(), self.path.text() or None, approve=False)
        self._show(snap)

    def approve(self) -> None:
        self._show(self.loop.approve())

    def resume(self) -> None:
        self._show(self.loop.resume())

    def cancel(self) -> None:
        self.loop.cancel()
        self._show(self.loop.snapshot())

    def realtime(self) -> None:
        payload = assist_realtime(ask_model=False)
        self.findings.setPlainText(str(payload["measured"]))
        self.logs.appendPlainText(payload["note"])

    def refresh_memory(self) -> None:
        self.memory.setPlainText(str(load_memory()))
        self.history.setPlainText(str(load_last_run()))

    def _save_memory(self) -> None:
        try:
            payload = ast.literal_eval(self.memory.toPlainText())
        except Exception:
            self.logs.appendPlainText("memory edit rejected: expected a literal dict")
            return
        if not isinstance(payload, dict):
            self.logs.appendPlainText("memory edit rejected: expected a dict")
            return
        for section, value in payload.items():
            edit_memory(str(section), value)
        self.refresh_memory()

    def _clear_memory(self) -> None:
        delete_memory()
        self.refresh_memory()

    def _show(self, snap: dict) -> None:
        self.status.setText(f"{snap['status']}  intent {snap.get('intent')}  step {snap.get('step_index')}")
        self.progress.setText(f"progress: {snap.get('progress') or '0/0'}")
        self.plan_view.setPlainText(str(snap.get("plan")))
        self.timeline.setPlainText("\n".join(str(item) for item in snap.get("timeline") or []))
        diagnosis = snap.get("diagnosis") or {}
        self.findings.setPlainText(
            str(
                {
                    "measured": diagnosis.get("measured"),
                    "findings": diagnosis.get("findings"),
                    "inference": diagnosis.get("inference"),
                    "proposed": diagnosis.get("proposed_actions"),
                    "preview": snap.get("preview"),
                    "verified": snap.get("verified"),
                }
            )
        )
        self.comparison.setPlainText(str(snap.get("verified") or {}))
        self.logs.setPlainText("\n".join(snap.get("logs") or []))
        usage = snap.get("tokens") or (diagnosis.get("model") or {}).get("usage")
        self.tokens.setText(f"tokens: {usage or 'n/a'}")
        if snap.get("error"):
            self.logs.appendPlainText(snap["error"])
        self.refresh_memory()
