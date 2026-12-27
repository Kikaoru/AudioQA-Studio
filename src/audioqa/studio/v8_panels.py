"""V8 studio panels: backend status, performance, before/after, benchmarks."""
from __future__ import annotations

import os
import time
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from audioqa.dsp.backend import backend_status, select_backend
from audioqa.studio.i18n import t


def process_stats() -> dict[str, str]:
    cpu = "n/a"
    memory = "n/a"
    try:
        load = os.getloadavg()[0]
        cpu = f"{load:.2f} load"
    except (AttributeError, OSError):
        pass
    status = Path("/proc/self/status")
    if status.exists():
        for line in status.read_text(encoding="utf-8").splitlines():
            if line.startswith("VmRSS:"):
                memory = line.split(":", 1)[1].strip()
                break
    return {"cpu": cpu, "memory": memory}


class PerformancePanel(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        row = QHBoxLayout()
        self.backend = QComboBox()
        self.backend.addItem("auto", "auto")
        self.backend.addItem("native", "native")
        self.backend.addItem("python", "python")
        self.apply_btn = QPushButton()
        row.addWidget(self.backend, 1)
        row.addWidget(self.apply_btn)
        self.status = QLabel()
        self.metrics = QLabel()
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        layout.addLayout(row)
        layout.addWidget(self.status)
        layout.addWidget(self.metrics)
        layout.addWidget(self.log, 1)
        self.apply_btn.clicked.connect(self.apply_backend)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(1000)
        self._started = time.perf_counter()
        self.retranslate()
        self.refresh()

    def retranslate(self) -> None:
        self.apply_btn.setText(t("apply_backend"))

    def apply_backend(self) -> None:
        name = str(self.backend.currentData())
        active = select_backend(name, announce=False)
        self.log.appendPlainText(f"backend requested={name} active={active}")
        self.refresh()

    def refresh(self) -> None:
        status = backend_status()
        stats = process_stats()
        elapsed = time.perf_counter() - self._started
        self.status.setText(
            t(
                "backend_status",
                active=status["active"],
                requested=status["requested"],
                message=status["message"],
            )
        )
        self.metrics.setText(
            t(
                "perf_metrics",
                elapsed=f"{elapsed:.1f}",
                cpu=stats["cpu"],
                memory=stats["memory"],
            )
        )

    def note(self, text: str) -> None:
        self.log.appendPlainText(text)


class BeforeAfterPanel(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["metric", "before", "after", "delta"])
        layout.addWidget(self.table)

    def show_metrics(self, before: dict, after: dict) -> None:
        keys = sorted(set(before) | set(after))
        self.table.setRowCount(len(keys))
        for row, key in enumerate(keys):
            left = before.get(key, "")
            right = after.get(key, "")
            delta = ""
            try:
                delta = f"{float(right) - float(left):.6g}"
            except (TypeError, ValueError):
                delta = ""
            for column, value in enumerate((key, left, right, delta)):
                self.table.setItem(row, column, QTableWidgetItem(str(value)))


class BenchmarkPanel(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        self.reload_btn = QPushButton()
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        layout.addWidget(self.reload_btn)
        layout.addWidget(self.view, 1)
        self.reload_btn.clicked.connect(self.reload)
        self.retranslate()
        self.reload()

    def retranslate(self) -> None:
        self.reload_btn.setText(t("reload_benchmarks"))

    def reload(self) -> None:
        path = Path("BENCHMARKS.md")
        if path.exists():
            self.view.setPlainText(path.read_text(encoding="utf-8"))
        else:
            self.view.setPlainText(t("no_benchmarks"))
