"""Persistent application settings."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QByteArray, QSettings


ORG = "AudioQA"
APP = "Studio"


class AppSettings:
    def __init__(self) -> None:
        self._store = QSettings(ORG, APP)

    def language(self) -> str:
        value = str(self._store.value("language", "en"))
        return value if value in {"en", "zh"} else "en"

    def set_language(self, language: str) -> None:
        self._store.setValue("language", language)

    def workers(self) -> int:
        try:
            return max(1, int(self._store.value("workers", 4)))
        except (TypeError, ValueError):
            return 4

    def set_workers(self, workers: int) -> None:
        self._store.setValue("workers", max(1, int(workers)))

    def confirm_repair(self) -> bool:
        return _as_bool(self._store.value("confirm_repair", True), True)

    def set_confirm_repair(self, value: bool) -> None:
        self._store.setValue("confirm_repair", bool(value))

    def open_compare_after_repair(self) -> bool:
        return _as_bool(self._store.value("open_compare", True), True)

    def set_open_compare_after_repair(self, value: bool) -> None:
        self._store.setValue("open_compare", bool(value))

    def remember_library(self) -> bool:
        return _as_bool(self._store.value("remember_library", True), True)

    def set_remember_library(self, value: bool) -> None:
        self._store.setValue("remember_library", bool(value))

    def output_dir(self) -> Path:
        raw = str(self._store.value("output_dir", str(Path.home() / "AudioQA" / "runs")))
        return Path(raw)

    def set_output_dir(self, path: Path) -> None:
        self._store.setValue("output_dir", str(path))

    def last_library(self) -> Path | None:
        raw = self._store.value("last_library", "")
        if not raw:
            return None
        return Path(str(raw))

    def set_last_library(self, path: Path | None) -> None:
        self._store.setValue("last_library", "" if path is None else str(path))

    def last_spec(self) -> Path | None:
        raw = self._store.value("last_spec", "")
        if not raw:
            return None
        return Path(str(raw))

    def set_last_spec(self, path: Path | None) -> None:
        self._store.setValue("last_spec", "" if path is None else str(path))

    def recent_libraries(self) -> list[str]:
        raw = self._store.value("recent", [])
        if isinstance(raw, str):
            return [raw] if raw else []
        return [str(item) for item in (raw or []) if item]

    def add_recent(self, path: Path) -> None:
        items = [str(path)] + [item for item in self.recent_libraries() if item != str(path)]
        self._store.setValue("recent", items[:12])

    def clear_recent(self) -> None:
        self._store.setValue("recent", [])

    def geometry(self) -> QByteArray | None:
        value = self._store.value("geometry")
        return value if isinstance(value, QByteArray) else None

    def set_geometry(self, data: QByteArray) -> None:
        self._store.setValue("geometry", data)

    def window_state(self) -> QByteArray | None:
        value = self._store.value("window_state")
        return value if isinstance(value, QByteArray) else None

    def set_window_state(self, data: QByteArray) -> None:
        self._store.setValue("window_state", data)

    def workspace_name(self) -> str:
        return str(self._store.value("workspace", "default"))

    def set_workspace_name(self, name: str) -> None:
        self._store.setValue("workspace", name)

    def save_named_workspace(self, name: str, state: QByteArray) -> None:
        self._store.setValue(f"workspace/{name}", state)

    def named_workspace(self, name: str) -> QByteArray | None:
        value = self._store.value(f"workspace/{name}")
        return value if isinstance(value, QByteArray) else None

    def theme(self) -> str:
        value = str(self._store.value("theme", "light"))
        return value if value in {"light", "dark"} else "light"

    def set_theme(self, name: str) -> None:
        self._store.setValue("theme", name if name in {"light", "dark"} else "light")

    def backend(self) -> str:
        value = str(self._store.value("backend", "auto"))
        return value if value in {"auto", "native", "python"} else "auto"

    def set_backend(self, name: str) -> None:
        self._store.setValue("backend", name if name in {"auto", "native", "python"} else "auto")


def _as_bool(value: object, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    return str(value).lower() in {"1", "true", "yes"}
