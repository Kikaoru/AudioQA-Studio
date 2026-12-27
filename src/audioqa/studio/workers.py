"""Background scan, repair, and demo generation."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal

from audioqa.errors import ScanCancelled
from audioqa.studio.session import Session


class JobWorker(QObject):
    progress = Signal(str, int, int, str)
    finished = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, session: Session, kind: str, demo_path: Path | None = None) -> None:
        super().__init__()
        self._session = session
        self._kind = kind
        self._demo_path = demo_path
        self._cancel = False

    def request_cancel(self) -> None:
        self._cancel = True

    def run(self) -> None:
        try:
            if self._kind == "demo":
                assert self._demo_path is not None
                path = self._session.generate_demo(self._demo_path)
                self.finished.emit({"kind": "demo", "path": str(path)})
                return
            if self._kind == "scan":
                outcome = self._session.scan(progress=self._emit_progress, cancel=self._is_cancelled)
                self.finished.emit({"kind": "scan", "outcome": outcome})
                return
            if self._kind == "repair":
                outcome = self._session.repair(progress=self._emit_progress, cancel=self._is_cancelled)
                self.finished.emit({"kind": "repair", "outcome": outcome})
                return
            raise RuntimeError(f"Unknown job: {self._kind}")
        except ScanCancelled:
            self.cancelled.emit()
        except Exception as error:
            self.failed.emit(str(error))

    def _is_cancelled(self) -> bool:
        return self._cancel

    def _emit_progress(self, stage: str, done: int, total: int, name: str) -> None:
        self.progress.emit(stage, done, total, name)


class JobThread:
    def __init__(self, worker: JobWorker) -> None:
        self.thread = QThread()
        self.worker = worker
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.finished.connect(self.thread.quit)
        self.worker.failed.connect(self.thread.quit)
        self.worker.cancelled.connect(self.thread.quit)

    def start(self) -> None:
        self.thread.start()

    def is_running(self) -> bool:
        return self.thread.isRunning()
