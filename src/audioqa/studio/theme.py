"""Industrial desktop palette and Qt stylesheet."""
from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

FONT_FAMILIES = ["Segoe UI", "Tahoma", "Nimbus Sans", "Noto Sans", "DejaVu Sans", "Sans Serif"]

# Low-saturation gray, silver-gray, dark blue-gray.
C_WINDOW = "#c5c9d0"
C_PANEL = "#d8dbe0"
C_BASE = "#eef0f3"
C_ALT = "#e2e5ea"
C_TEXT = "#1c2128"
C_MUTED = "#4a5360"
C_BORDER = "#8b929c"
C_BORDER_DARK = "#5c6570"
C_HEADER = "#3a4553"
C_HEADER_TEXT = "#e8eaed"
C_TOOLBAR = "#b7bdc6"
C_SELECT = "#4a6278"
C_SELECT_TEXT = "#f4f6f8"
C_HIGHLIGHT = "#3d5a73"
C_ERROR = "#8a3a3a"
C_WARN = "#7a6230"
C_OK = "#2f5a40"
C_GRID = "#c0c5cc"
C_STATUS = "#3a4553"


STYLESHEET = f"""
* {{
    font-family: "Segoe UI", Tahoma, "Noto Sans", "DejaVu Sans", sans-serif;
    font-size: 12px;
}}
QMainWindow, QDialog {{
    background: {C_WINDOW};
    color: {C_TEXT};
}}
QMenuBar {{
    background: {C_HEADER};
    color: {C_HEADER_TEXT};
    border-bottom: 1px solid {C_BORDER_DARK};
    padding: 1px 2px;
}}
QMenuBar::item {{
    background: transparent;
    padding: 3px 8px;
}}
QMenuBar::item:selected {{
    background: {C_HIGHLIGHT};
}}
QMenu {{
    background: {C_PANEL};
    color: {C_TEXT};
    border: 1px solid {C_BORDER_DARK};
    padding: 2px;
}}
QMenu::item {{
    padding: 3px 22px 3px 24px;
}}
QMenu::item:selected {{
    background: {C_SELECT};
    color: {C_SELECT_TEXT};
}}
QMenu::separator {{
    height: 1px;
    background: {C_BORDER};
    margin: 3px 6px;
}}
QToolBar {{
    background: {C_TOOLBAR};
    border-bottom: 1px solid {C_BORDER_DARK};
    spacing: 2px;
    padding: 2px;
}}
QToolButton {{
    background: transparent;
    border: 1px solid transparent;
    padding: 2px 6px;
    color: {C_TEXT};
}}
QToolButton:hover {{
    background: {C_PANEL};
    border: 1px solid {C_BORDER};
}}
QToolButton:pressed, QToolButton:checked {{
    background: {C_ALT};
    border: 1px solid {C_BORDER_DARK};
}}
QStatusBar {{
    background: {C_STATUS};
    color: {C_HEADER_TEXT};
    border-top: 1px solid {C_BORDER_DARK};
}}
QStatusBar QLabel {{
    color: {C_HEADER_TEXT};
    padding: 0 8px;
}}
QDockWidget {{
    titlebar-close-icon: none;
    color: {C_TEXT};
    font-weight: 600;
}}
QDockWidget::title {{
    background: {C_HEADER};
    color: {C_HEADER_TEXT};
    padding: 3px 6px;
    border: 1px solid {C_BORDER_DARK};
    text-align: left;
}}
QTabWidget::pane {{
    border: 1px solid {C_BORDER};
    background: {C_PANEL};
    top: -1px;
}}
QTabBar::tab {{
    background: {C_TOOLBAR};
    color: {C_TEXT};
    border: 1px solid {C_BORDER};
    border-bottom: none;
    padding: 3px 10px;
    margin-right: 1px;
    min-width: 64px;
}}
QTabBar::tab:selected {{
    background: {C_PANEL};
    border-bottom: 1px solid {C_PANEL};
}}
QTabBar::tab:!selected {{
    margin-top: 2px;
}}
QTableView, QTreeView, QListView, QPlainTextEdit, QTextEdit, QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {C_BASE};
    color: {C_TEXT};
    border: 1px solid {C_BORDER};
    selection-background-color: {C_SELECT};
    selection-color: {C_SELECT_TEXT};
    gridline-color: {C_GRID};
}}
QHeaderView::section {{
    background: {C_TOOLBAR};
    color: {C_TEXT};
    border: none;
    border-right: 1px solid {C_BORDER};
    border-bottom: 1px solid {C_BORDER_DARK};
    padding: 3px 6px;
    font-weight: 600;
}}
QTableView {{
    alternate-background-color: {C_ALT};
}}
QTreeView::item, QTableView::item {{
    padding: 1px 4px;
    min-height: 18px;
}}
QTreeView::item:selected, QTableView::item:selected {{
    background: {C_SELECT};
    color: {C_SELECT_TEXT};
}}
QPushButton {{
    background: {C_TOOLBAR};
    color: {C_TEXT};
    border: 1px solid {C_BORDER_DARK};
    padding: 3px 10px;
    min-height: 18px;
    border-radius: 1px;
}}
QPushButton:hover {{
    background: {C_PANEL};
}}
QPushButton:pressed {{
    background: {C_ALT};
}}
QPushButton:disabled {{
    color: {C_MUTED};
    background: {C_WINDOW};
}}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    padding: 1px 4px;
    min-height: 18px;
    border-radius: 0px;
}}
QComboBox::drop-down {{
    width: 16px;
    border-left: 1px solid {C_BORDER};
}}
QProgressBar {{
    background: {C_BASE};
    border: 1px solid {C_BORDER_DARK};
    text-align: center;
    color: {C_TEXT};
    max-height: 14px;
}}
QProgressBar::chunk {{
    background: {C_HIGHLIGHT};
}}
QSplitter::handle {{
    background: {C_BORDER};
}}
QSplitter::handle:horizontal {{
    width: 3px;
}}
QSplitter::handle:vertical {{
    height: 3px;
}}
QGroupBox {{
    border: 1px solid {C_BORDER};
    margin-top: 8px;
    padding-top: 8px;
    font-weight: 600;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 6px;
    padding: 0 3px;
}}
QCheckBox, QRadioButton, QLabel {{
    color: {C_TEXT};
}}
QScrollBar:vertical {{
    background: {C_PANEL};
    width: 12px;
    border: 1px solid {C_BORDER};
}}
QScrollBar::handle:vertical {{
    background: {C_TOOLBAR};
    min-height: 20px;
    border: 1px solid {C_BORDER};
}}
QScrollBar:horizontal {{
    background: {C_PANEL};
    height: 12px;
    border: 1px solid {C_BORDER};
}}
QScrollBar::handle:horizontal {{
    background: {C_TOOLBAR};
    min-width: 20px;
    border: 1px solid {C_BORDER};
}}
QToolTip {{
    background: {C_BASE};
    color: {C_TEXT};
    border: 1px solid {C_BORDER_DARK};
    padding: 2px 4px;
}}
"""


DARK_STYLESHEET = """
* {
    font-family: "Segoe UI", Tahoma, "Noto Sans", "DejaVu Sans", sans-serif;
    font-size: 12px;
}
QMainWindow, QDialog, QWidget {
    background: #2b3038;
    color: #d7dbe0;
}
QMenuBar {
    background: #1f242b;
    color: #e8eaed;
    border-bottom: 1px solid #11151a;
    padding: 1px 2px;
}
QMenuBar::item { background: transparent; padding: 3px 8px; }
QMenuBar::item:selected { background: #3d5a73; }
QMenu { background: #323842; color: #d7dbe0; border: 1px solid #11151a; padding: 2px; }
QMenu::item { padding: 3px 22px 3px 24px; }
QMenu::item:selected { background: #4a6278; color: #f4f6f8; }
QToolBar { background: #343b45; border-bottom: 1px solid #11151a; spacing: 2px; padding: 2px; }
QToolButton { background: transparent; border: 1px solid transparent; padding: 2px 6px; color: #d7dbe0; }
QToolButton:hover { background: #3d4652; border: 1px solid #5c6570; }
QStatusBar { background: #1f242b; color: #e8eaed; }
QStatusBar QLabel { color: #e8eaed; padding: 0 8px; }
QDockWidget { color: #d7dbe0; font-weight: 600; }
QDockWidget::title { background: #1f242b; color: #e8eaed; padding: 3px 6px; }
QTabWidget::pane { border: 1px solid #5c6570; background: #323842; }
QTabBar::tab { background: #343b45; color: #d7dbe0; border: 1px solid #5c6570; padding: 3px 10px; }
QTabBar::tab:selected { background: #323842; }
QHeaderView::section { background: #1f242b; color: #e8eaed; padding: 3px 6px; border: 1px solid #11151a; }
QTableView, QTreeWidget, QPlainTextEdit, QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background: #252a31; color: #d7dbe0; border: 1px solid #5c6570; alternate-background-color: #2c323b;
}
QPushButton { background: #343b45; color: #d7dbe0; border: 1px solid #5c6570; padding: 3px 8px; }
QProgressBar { border: 1px solid #5c6570; background: #252a31; text-align: center; }
QProgressBar::chunk { background: #4a6278; }
QSplitter::handle { background: #1f242b; }
"""


def apply_theme(app: QApplication, name: str = "light") -> None:
    app.setStyle("Fusion")
    font = QFont()
    font.setFamilies(FONT_FAMILIES)
    font.setPointSize(9)
    app.setFont(font)
    palette = QPalette()
    if name == "dark":
        palette.setColor(QPalette.ColorRole.Window, QColor("#2b3038"))
        palette.setColor(QPalette.ColorRole.WindowText, QColor("#d7dbe0"))
        palette.setColor(QPalette.ColorRole.Base, QColor("#252a31"))
        palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#2c323b"))
        palette.setColor(QPalette.ColorRole.Text, QColor("#d7dbe0"))
        palette.setColor(QPalette.ColorRole.Button, QColor("#343b45"))
        palette.setColor(QPalette.ColorRole.ButtonText, QColor("#d7dbe0"))
        palette.setColor(QPalette.ColorRole.Highlight, QColor("#4a6278"))
        palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#f4f6f8"))
        palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#252a31"))
        palette.setColor(QPalette.ColorRole.ToolTipText, QColor("#d7dbe0"))
        app.setPalette(palette)
        app.setStyleSheet(DARK_STYLESHEET)
        return
    palette.setColor(QPalette.ColorRole.Window, QColor(C_WINDOW))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(C_TEXT))
    palette.setColor(QPalette.ColorRole.Base, QColor(C_BASE))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(C_ALT))
    palette.setColor(QPalette.ColorRole.Text, QColor(C_TEXT))
    palette.setColor(QPalette.ColorRole.Button, QColor(C_TOOLBAR))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(C_TEXT))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(C_SELECT))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(C_SELECT_TEXT))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(C_BASE))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(C_TEXT))
    app.setPalette(palette)
    app.setStyleSheet(STYLESHEET)
