"""Consistent 16x16 engineering icons drawn at runtime."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygon

_CACHE: dict[str, QIcon] = {}

INK = QColor("#2a3340")
ACCENT = QColor("#3d5a73")
PAPER = QColor("#e8eaed")
WARN = QColor("#7a6230")
OK = QColor("#2f5a40")
ERR = QColor("#8a3a3a")


def icon(name: str) -> QIcon:
    cached = _CACHE.get(name)
    if cached is not None:
        return cached
    pixmap = QPixmap(16, 16)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    painter.setPen(QPen(INK, 1))
    _DRAW.get(name, _draw_dot)(painter)
    painter.end()
    result = QIcon(pixmap)
    _CACHE[name] = result
    return result


def _draw_dot(p: QPainter) -> None:
    p.fillRect(6, 6, 4, 4, INK)


def _draw_folder(p: QPainter) -> None:
    p.fillRect(1, 5, 14, 9, QColor("#c4b48a"))
    p.fillRect(1, 3, 6, 3, QColor("#c4b48a"))
    p.drawRect(1, 5, 13, 8)
    p.drawRect(1, 3, 6, 2)


def _draw_scan(p: QPainter) -> None:
    p.drawRect(2, 2, 11, 11)
    p.drawLine(4, 8, 12, 8)
    p.drawLine(8, 4, 8, 12)
    p.setPen(QPen(ACCENT, 1))
    p.drawRect(1, 1, 13, 13)


def _draw_repair(p: QPainter) -> None:
    p.drawLine(3, 12, 12, 3)
    p.drawLine(4, 13, 13, 4)
    p.drawRect(10, 2, 3, 3)
    p.drawRect(2, 10, 3, 3)


def _draw_stop(p: QPainter) -> None:
    p.fillRect(4, 4, 8, 8, ERR)
    p.drawRect(4, 4, 8, 8)


def _draw_play(p: QPainter) -> None:
    poly = QPolygon([QPoint(4, 3), QPoint(13, 8), QPoint(4, 13)])
    p.setBrush(OK)
    p.drawPolygon(poly)


def _draw_compare(p: QPainter) -> None:
    p.drawRect(1, 3, 6, 10)
    p.drawRect(9, 3, 6, 10)
    p.drawLine(7, 8, 9, 8)


def _draw_spec(p: QPainter) -> None:
    p.drawRect(3, 1, 10, 14)
    p.drawLine(5, 4, 11, 4)
    p.drawLine(5, 7, 11, 7)
    p.drawLine(5, 10, 9, 10)


def _draw_prefs(p: QPainter) -> None:
    p.drawEllipse(4, 4, 8, 8)
    p.drawRect(7, 1, 2, 3)
    p.drawRect(7, 12, 2, 3)
    p.drawRect(1, 7, 3, 2)
    p.drawRect(12, 7, 3, 2)


def _draw_save(p: QPainter) -> None:
    p.drawRect(2, 2, 12, 12)
    p.fillRect(4, 2, 8, 5, ACCENT)
    p.drawRect(5, 9, 6, 4)


def _draw_log(p: QPainter) -> None:
    p.drawRect(2, 1, 12, 14)
    p.drawLine(4, 4, 12, 4)
    p.drawLine(4, 7, 12, 7)
    p.drawLine(4, 10, 10, 10)


def _draw_file(p: QPainter) -> None:
    p.drawRect(3, 1, 10, 14)
    p.drawLine(8, 1, 13, 6)
    p.drawLine(8, 1, 8, 6)
    p.drawLine(8, 6, 13, 6)


def _draw_warning(p: QPainter) -> None:
    poly = QPolygon([QPoint(8, 1), QPoint(15, 14), QPoint(1, 14)])
    p.setBrush(QColor("#d8c48a"))
    p.drawPolygon(poly)
    p.drawLine(8, 5, 8, 9)
    p.drawPoint(8, 12)


def _draw_error(p: QPainter) -> None:
    p.setBrush(QColor("#d0a0a0"))
    p.drawEllipse(2, 2, 12, 12)
    p.drawLine(5, 5, 11, 11)
    p.drawLine(11, 5, 5, 11)


def _draw_ok(p: QPainter) -> None:
    p.setBrush(QColor("#a8c4b0"))
    p.drawEllipse(2, 2, 12, 12)
    p.drawLine(4, 8, 7, 11)
    p.drawLine(7, 11, 12, 5)


_DRAW = {
    "folder": _draw_folder,
    "scan": _draw_scan,
    "repair": _draw_repair,
    "stop": _draw_stop,
    "play": _draw_play,
    "compare": _draw_compare,
    "spec": _draw_spec,
    "prefs": _draw_prefs,
    "save": _draw_save,
    "log": _draw_log,
    "file": _draw_file,
    "warning": _draw_warning,
    "error": _draw_error,
    "ok": _draw_ok,
}
