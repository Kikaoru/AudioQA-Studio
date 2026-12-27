"""Application entry point."""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from audioqa.studio.main_window import MainWindow
from audioqa.studio.theme import apply_theme


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv if argv is None else argv)
    app = QApplication.instance() or QApplication(args)
    app.setApplicationName("AudioQA Studio")
    app.setOrganizationName("AudioQA")
    window = MainWindow()
    apply_theme(app, window.settings.theme())
    window.show()
    if argv is None:
        return app.exec()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
