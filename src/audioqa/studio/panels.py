"""Workspace tables, trees, inspector, log, tasks, spec, compare, report."""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QTableView,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from audioqa.models import FileResult, Finding, RepairResult
from audioqa.studio.audio import Player, waveform_peaks
from audioqa.studio.finding_text import finding_message
from audioqa.studio.i18n import t
from audioqa.studio.session import Session
from audioqa.studio.theme import C_BASE, C_ERROR, C_HIGHLIGHT, C_OK, C_WARN

ROLE_PATH = Qt.ItemDataRole.UserRole


def _fmt(value, digits: int = 2) -> str:
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def _status_for(result: FileResult | None) -> str:
    if result is None:
        return t("status_pending")
    if not result.metrics.readable:
        return t("status_unread")
    if any(item.severity == "error" for item in result.findings):
        return t("status_error")
    if result.findings:
        return t("status_issue")
    return t("status_clean")


class AssetTableModel(QAbstractTableModel):
    HEADERS = (
        "col_file", "col_category", "col_format", "col_rate", "col_depth",
        "col_ch", "col_duration", "col_lufs", "col_peak", "col_findings", "col_status",
    )

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[dict] = []
        self.filter_mode = "all"
        self.query = ""
        self.category_filter = ""

    def set_rows(self, rows: list[dict]) -> None:
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def visible_rows(self) -> list[dict]:
        items = []
        query = self.query.lower().strip()
        for row in self.rows:
            if query and query not in row["file"].lower() and query not in str(row.get("category", "")).lower() and query not in str(row.get("asset_type", "")).lower():
                continue
            if self.category_filter and row.get("asset_type") != self.category_filter:
                continue
            mode = self.filter_mode
            if mode == "issues" and row["finding_count"] == 0:
                continue
            if mode == "errors" and row["error_count"] == 0:
                continue
            if mode == "repairable" and not row["repairable"]:
                continue
            if mode == "clean" and row["finding_count"] != 0:
                continue
            items.append(row)
        return items

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.visible_rows())

    def columnCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.HEADERS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            return t(self.HEADERS[section])
        return str(section + 1)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        row = self.visible_rows()[index.row()]
        if role == ROLE_PATH:
            return row["file"]
        if role == Qt.ItemDataRole.ForegroundRole:
            if row["error_count"]:
                return QColor(C_ERROR)
            if row["finding_count"]:
                return QColor(C_WARN)
            return None
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        values = [
            row["file"], row["category"], row["format"], row["rate"], row["depth"],
            row["channels"], row["duration"], row["lufs"], row["peak"],
            str(row["finding_count"]), row["status"],
        ]
        return values[index.column()]

    def sort(self, column: int, order: Qt.SortOrder = Qt.SortOrder.AscendingOrder) -> None:
        keys = (
            "file", "category", "format", "rate", "depth", "channels",
            "duration", "lufs", "peak", "finding_count", "status",
        )
        key = keys[column] if 0 <= column < len(keys) else "file"
        reverse = order == Qt.SortOrder.DescendingOrder

        def sort_value(row: dict):
            value = row.get(key)
            if value in ("", None):
                return (1, "")
            if isinstance(value, str):
                try:
                    return (0, float(value))
                except ValueError:
                    return (0, value.lower())
            return (0, value)

        self.beginResetModel()
        self.rows.sort(key=sort_value, reverse=reverse)
        self.endResetModel()

    def retranslate(self) -> None:
        self.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, len(self.HEADERS) - 1)
        if self.rows:
            self.dataChanged.emit(self.index(0, 0), self.index(self.rowCount() - 1, self.columnCount() - 1))


class FindingTableModel(QAbstractTableModel):
    HEADERS = ("col_severity", "col_code", "col_file", "col_message", "col_repairable")

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[Finding] = []
        self.query = ""

    def set_findings(self, findings: list[Finding]) -> None:
        self.beginResetModel()
        self.rows = findings
        self.endResetModel()

    def visible(self) -> list[Finding]:
        query = self.query.lower().strip()
        if not query:
            return self.rows
        return [
            item for item in self.rows
            if query in (item.file or "").lower()
            or query in item.code.lower()
            or query in finding_message(item).lower()
            or query in item.message.lower()
        ]

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.visible())

    def columnCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.HEADERS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            return t(self.HEADERS[section])
        return str(section + 1)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        item = self.visible()[index.row()]
        if role == ROLE_PATH:
            return item.file
        if role == Qt.ItemDataRole.ForegroundRole:
            if item.severity == "error":
                return QColor(C_ERROR)
            if item.severity == "warning":
                return QColor(C_WARN)
            return None
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        severity = {"error": t("sev_error"), "warning": t("sev_warning"), "info": t("sev_info")}.get(
            item.severity, item.severity
        )
        values = [
            severity,
            item.code,
            item.file or "",
            finding_message(item),
            t("yes") if item.repairable else t("no"),
        ]
        return values[index.column()]

    def retranslate(self) -> None:
        self.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, len(self.HEADERS) - 1)


class LibraryPanel(QWidget):
    file_selected = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText(t("filter"))
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setUniformRowHeights(True)
        layout.addWidget(self.filter)
        layout.addWidget(self.tree)
        self.filter.textChanged.connect(self._apply_filter)
        self.tree.itemSelectionChanged.connect(self._emit_selection)
        self._root_path: Path | None = None

    def retranslate(self) -> None:
        self.filter.setPlaceholderText(t("filter"))

    def populate(self, library: Path | None, files: list[Path], results: dict[str, FileResult]) -> None:
        self.tree.clear()
        self._root_path = library
        if library is None:
            return
        root_item = QTreeWidgetItem([library.name])
        root_item.setData(0, ROLE_PATH, "")
        self.tree.addTopLevelItem(root_item)
        folders: dict[str, QTreeWidgetItem] = {"": root_item}
        for path in files:
            relative = path.resolve().relative_to(library.resolve()).as_posix() if library.is_dir() else path.name
            parts = relative.split("/")
            parent_key = ""
            parent = root_item
            for part in parts[:-1]:
                key = f"{parent_key}/{part}" if parent_key else part
                if key not in folders:
                    node = QTreeWidgetItem([part])
                    node.setData(0, ROLE_PATH, "")
                    parent.addChild(node)
                    folders[key] = node
                parent = folders[key]
                parent_key = key
            result = results.get(relative)
            label = parts[-1]
            if result is not None and result.findings:
                label = f"{label}  [{len(result.findings)}]"
            leaf = QTreeWidgetItem([label])
            leaf.setData(0, ROLE_PATH, relative)
            parent.addChild(leaf)
        self.tree.expandAll()
        self._apply_filter(self.filter.text())

    def select_file(self, relative: str) -> None:
        matches = self.tree.findItems(relative.split("/")[-1], Qt.MatchFlag.MatchContains | Qt.MatchFlag.MatchRecursive)
        for item in matches:
            if item.data(0, ROLE_PATH) == relative:
                self.tree.setCurrentItem(item)
                return

    def _emit_selection(self) -> None:
        items = self.tree.selectedItems()
        if not items:
            return
        relative = items[0].data(0, ROLE_PATH)
        if relative:
            self.file_selected.emit(str(relative))

    def _apply_filter(self, text: str) -> None:
        query = text.lower().strip()

        def walk(item: QTreeWidgetItem) -> bool:
            visible_child = False
            for index in range(item.childCount()):
                visible_child = walk(item.child(index)) or visible_child
            relative = str(item.data(0, ROLE_PATH) or "")
            match = (not query) or query in item.text(0).lower() or query in relative.lower()
            show = match or visible_child or item.parent() is None
            item.setHidden(not show)
            return show

        for index in range(self.tree.topLevelItemCount()):
            walk(self.tree.topLevelItem(index))


class AssetsPanel(QWidget):
    file_selected = Signal(str)
    context_requested = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)
        bar = QHBoxLayout()
        bar.setSpacing(4)
        self.filter_label = QLabel(t("filter"))
        self.mode = QComboBox()
        self.search = QLineEdit()
        bar.addWidget(self.filter_label)
        bar.addWidget(self.mode)
        bar.addWidget(self.search, 1)
        self.model = AssetTableModel()
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setSortingEnabled(True)
        header_view = self.table.horizontalHeader()
        header_view.setSectionsMovable(True)
        header_view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.verticalHeader().setDefaultSectionSize(20)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setStretchLastSection(True)
        header.setMinimumSectionSize(48)
        self.table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.table.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        layout.addLayout(bar)
        layout.addWidget(self.table)
        self._fill_modes()
        self.mode.currentIndexChanged.connect(self._mode_changed)
        self.search.textChanged.connect(self._query_changed)
        self.table.selectionModel().selectionChanged.connect(self._emit_selection)
        self.table.customContextMenuRequested.connect(self._context)

    def _fill_modes(self) -> None:
        current = self.mode.currentData()
        self.mode.blockSignals(True)
        self.mode.clear()
        for key, data in (
            ("filter_all", "all"),
            ("filter_issues", "issues"),
            ("filter_errors", "errors"),
            ("filter_repairable", "repairable"),
            ("filter_clean", "clean"),
        ):
            self.mode.addItem(t(key), data)
        if current:
            index = self.mode.findData(current)
            if index >= 0:
                self.mode.setCurrentIndex(index)
        self.mode.blockSignals(False)

    def retranslate(self) -> None:
        self.filter_label.setText(t("filter"))
        self._fill_modes()
        self.model.retranslate()

    def set_session(self, session: Session) -> None:
        results = session.result_map()
        rows = []
        files = session.discovered
        if session.library is None:
            self.model.set_rows([])
            return
        library = session.library
        for path in files:
            relative = path.resolve().relative_to(library.resolve()).as_posix() if library.is_dir() else path.name
            result = results.get(relative)
            metrics = result.metrics if result else None
            findings = result.findings if result else []
            record = None
            if session.asset_library is not None:
                record = session.asset_library.records.get(relative)
            rows.append({
                "file": relative,
                "category": (metrics.category if metrics else "") or "",
                "asset_type": (
                    (metrics.asset_type if metrics else None)
                    or (record.asset_type if record else "")
                    or ""
                ),
                "format": (metrics.format if metrics else "") or "",
                "rate": metrics.sample_rate if metrics and metrics.sample_rate else "",
                "depth": metrics.bit_depth if metrics and metrics.bit_depth else "",
                "channels": metrics.channels if metrics and metrics.channels else "",
                "duration": _fmt(metrics.duration_s) if metrics else "",
                "lufs": _fmt(metrics.loudness_lufs) if metrics else "",
                "peak": _fmt(metrics.peak, 3) if metrics else "",
                "finding_count": len(findings),
                "error_count": sum(1 for item in findings if item.severity == "error"),
                "repairable": any(item.repairable for item in findings),
                "status": _status_for(result),
            })
        self.model.set_rows(rows)
        self.table.resizeColumnsToContents()
        self.table.setColumnWidth(0, max(200, self.table.columnWidth(0)))

    def selected_files(self) -> list[str]:
        files = []
        for index in self.table.selectionModel().selectedRows():
            value = self.model.data(index, ROLE_PATH)
            if value:
                files.append(str(value))
        return files

    def select_file(self, relative: str) -> None:
        for row, item in enumerate(self.model.visible_rows()):
            if item["file"] == relative:
                self.table.selectRow(row)
                return

    def _mode_changed(self) -> None:
        self.model.filter_mode = str(self.mode.currentData() or "all")
        self.model.set_rows(self.model.rows)

    def _query_changed(self, text: str) -> None:
        self.model.query = text
        self.model.set_rows(self.model.rows)

    def _emit_selection(self) -> None:
        files = self.selected_files()
        if files:
            self.file_selected.emit(files[0])

    def _context(self, pos) -> None:
        index = self.table.indexAt(pos)
        if index.isValid():
            relative = self.model.data(index, ROLE_PATH)
            if relative:
                self.context_requested.emit(str(relative))


class FindingsPanel(QWidget):
    finding_selected = Signal(str)
    context_requested = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)
        self.search = QLineEdit()
        self.model = FindingTableModel()
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(20)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setStretchLastSection(False)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        layout.addWidget(self.search)
        layout.addWidget(self.table)
        self.search.textChanged.connect(self._query)
        self.table.selectionModel().selectionChanged.connect(self._emit)
        self.table.customContextMenuRequested.connect(self._context)

    def retranslate(self) -> None:
        self.search.setPlaceholderText(t("filter"))
        self.model.retranslate()

    def set_session(self, session: Session) -> None:
        findings = [finding for item in session.results for finding in item.findings]
        findings.extend(session.library_findings)
        self.model.set_findings(findings)
        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)

    def _query(self, text: str) -> None:
        self.model.query = text
        self.model.set_findings(self.model.rows)

    def _emit(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return
        relative = self.model.data(rows[0], ROLE_PATH)
        if relative:
            self.finding_selected.emit(str(relative))

    def _context(self, pos) -> None:
        index = self.table.indexAt(pos)
        if index.isValid():
            relative = self.model.data(index, ROLE_PATH)
            if relative:
                self.context_requested.emit(str(relative))


class InspectorPanel(QWidget):
    play_requested = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)
        self.empty = QLabel(t("inspector_empty"))
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels([t("col_metric"), t("col_detail")])
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setWordWrap(False)
        self.table.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.findings = QPlainTextEdit()
        self.findings.setReadOnly(True)
        self.findings.setMaximumHeight(120)
        buttons = QHBoxLayout()
        self.play_btn = QPushButton(t("play"))
        self.stop_btn = QPushButton(t("stop_play"))
        buttons.addWidget(self.play_btn)
        buttons.addWidget(self.stop_btn)
        buttons.addStretch(1)
        layout.addWidget(self.empty)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.findings)
        layout.addLayout(buttons)
        self._relative: str | None = None
        self.play_btn.clicked.connect(self._play)
        self.empty.show()
        self.table.hide()
        self.findings.hide()

    def retranslate(self) -> None:
        self.empty.setText(t("inspector_empty"))
        self.table.setHorizontalHeaderLabels([t("col_metric"), t("col_detail")])
        self.play_btn.setText(t("play"))
        self.stop_btn.setText(t("stop_play"))

    def show_file(self, session: Session, relative: str | None) -> None:
        self._relative = relative
        if not relative or session.library is None:
            self.empty.show()
            self.table.hide()
            self.findings.hide()
            return
        result = session.result_map().get(relative)
        self.empty.hide()
        self.table.show()
        self.findings.show()
        rows: list[tuple[str, str]] = [
            (t("metric_relative"), relative),
        ]
        if result is None:
            path = session.library / relative if session.library.is_dir() else session.library
            rows.append((t("metric_path"), str(path)))
            rows.append((t("col_status"), t("status_pending")))
            self._fill(rows)
            self.findings.setPlainText("")
            return
        metrics = result.metrics
        rows.extend([
            (t("metric_path"), metrics.path),
            (t("metric_category"), metrics.category or "-"),
            (t("metric_format"), f"{metrics.format or '-'} / {metrics.subtype or '-'}"),
            (t("metric_rate"), _fmt(metrics.sample_rate, 0)),
            (t("metric_depth"), _fmt(metrics.bit_depth, 0)),
            (t("metric_channels"), _fmt(metrics.channels, 0)),
            (t("metric_duration"), _fmt(metrics.duration_s, 3)),
            (t("metric_bytes"), _fmt(metrics.file_bytes, 0)),
            (t("metric_decoded"), _fmt(metrics.decoded_bytes, 0)),
            (t("metric_peak"), _fmt(metrics.peak, 4)),
            (t("metric_rms"), _fmt(metrics.rms_dbfs)),
            (t("metric_lufs"), _fmt(metrics.loudness_lufs)),
            (t("metric_clip"), _fmt(metrics.clipped_fraction, 4)),
            (t("metric_silence"), f"{_fmt(metrics.leading_silence_s, 3)} / {_fmt(metrics.trailing_silence_s, 3)}"),
            (t("metric_noise"), _fmt(metrics.noise_floor_dbfs)),
            (t("metric_snr"), _fmt(metrics.snr_db)),
            (t("metric_hum"), ", ".join(str(hz) for hz in metrics.hum_hz) or "-"),
            (t("metric_loop"), f"{_fmt(metrics.loop_seam_jump, 3)} / {_fmt(metrics.loop_seam_corr, 3)}"),
            (t("metric_hash"), metrics.sha256 or "-"),
        ])
        self._fill(rows)
        if result.findings:
            lines = [f"[{item.severity}] {item.code}: {finding_message(item)}" for item in result.findings]
            self.findings.setPlainText("\n".join(lines))
        else:
            self.findings.setPlainText(t("status_clean"))

    def current_file(self) -> str | None:
        return self._relative

    def _fill(self, rows: list[tuple[str, str]]) -> None:
        self.table.setRowCount(len(rows))
        for index, (key, value) in enumerate(rows):
            self.table.setItem(index, 0, QTableWidgetItem(key))
            self.table.setItem(index, 1, QTableWidgetItem(value))
        self.table.resizeRowsToContents()

    def _play(self) -> None:
        if self._relative:
            self.play_requested.emit(self._relative)


class LogPanel(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)
        bar = QHBoxLayout()
        self.clear_btn = QPushButton(t("clear_log"))
        bar.addStretch(1)
        bar.addWidget(self.clear_btn)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([t("col_time"), t("col_level"), t("col_entry")])
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(18)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        layout.addLayout(bar)
        layout.addWidget(self.table)
        self.clear_btn.clicked.connect(self.clear)

    def retranslate(self) -> None:
        self.clear_btn.setText(t("clear_log"))
        self.table.setHorizontalHeaderLabels([t("col_time"), t("col_level"), t("col_entry")])

    def append(self, stamp: str, level: str, message: str) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(stamp))
        self.table.setItem(row, 1, QTableWidgetItem(level))
        self.table.setItem(row, 2, QTableWidgetItem(message))
        self.table.scrollToBottom()

    def clear(self) -> None:
        self.table.setRowCount(0)


class TaskPanel(QWidget):
    cancel_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)
        self.status = QLabel(t("task_idle"))
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.detail = QLabel("")
        self.cancel_btn = QPushButton(t("cancel"))
        self.cancel_btn.setEnabled(False)
        row = QHBoxLayout()
        row.addWidget(self.bar, 1)
        row.addWidget(self.cancel_btn)
        layout.addWidget(self.status)
        layout.addLayout(row)
        layout.addWidget(self.detail)
        layout.addStretch(1)
        self.cancel_btn.clicked.connect(self.cancel_requested.emit)

    def retranslate(self) -> None:
        self.cancel_btn.setText(t("cancel"))
        if not self.cancel_btn.isEnabled():
            self.status.setText(t("task_idle"))

    def start(self, title: str) -> None:
        self.status.setText(title)
        self.bar.setValue(0)
        self.detail.setText("")
        self.cancel_btn.setEnabled(True)

    def update_progress(self, done: int, total: int, text: str) -> None:
        self.bar.setMaximum(max(total, 1))
        self.bar.setValue(done)
        self.detail.setText(text)

    def finish(self) -> None:
        self.status.setText(t("task_idle"))
        self.bar.setValue(0)
        self.detail.setText("")
        self.cancel_btn.setEnabled(False)


class WaveformView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._before = None
        self._after = None
        self.setMinimumHeight(72)

    def set_peaks(self, before, after) -> None:
        self._before = before
        self._after = after
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(C_BASE))
        painter.setPen(QPen(QColor("#8b929c"), 1))
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
        mid = self.height() // 2
        painter.drawLine(0, mid, self.width(), mid)
        self._draw_peaks(painter, self._before, QColor(C_HIGHLIGHT), 4, mid - 4)
        self._draw_peaks(painter, self._after, QColor(C_OK), mid + 4, self.height() - 4)
        painter.end()

    def _draw_peaks(self, painter: QPainter, peaks, color: QColor, top: int, bottom: int) -> None:
        if peaks is None or len(peaks) == 0:
            return
        painter.setPen(QPen(color, 1))
        height = max(1, bottom - top)
        center = (top + bottom) // 2
        width = max(1, self.width() - 2)
        for index, value in enumerate(peaks):
            x = 1 + int(index * width / max(len(peaks), 1))
            amp = int(min(1.0, float(value)) * (height // 2))
            painter.drawLine(x, center - amp, x, center + amp)


class ComparePanel(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.player = Player()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)
        self.empty = QLabel(t("compare_empty"))
        self.files = QComboBox()
        self.wave = WaveformView()
        self.metrics = QTableWidget(0, 3)
        self.metrics.setHorizontalHeaderLabels([t("col_metric"), t("col_before"), t("col_after")])
        self.metrics.verticalHeader().setVisible(False)
        metrics_header = self.metrics.horizontalHeader()
        metrics_header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        metrics_header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        metrics_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        buttons = QHBoxLayout()
        self.before_btn = QPushButton(t("play_before"))
        self.after_btn = QPushButton(t("play_after"))
        self.stop_btn = QPushButton(t("stop_play"))
        buttons.addWidget(self.before_btn)
        buttons.addWidget(self.after_btn)
        buttons.addWidget(self.stop_btn)
        buttons.addStretch(1)
        layout.addWidget(self.empty)
        layout.addWidget(self.files)
        layout.addWidget(self.wave)
        layout.addLayout(buttons)
        layout.addWidget(self.metrics, 1)
        self._repairs: list[RepairResult] = []
        self.files.currentIndexChanged.connect(self._show_current)
        self.before_btn.clicked.connect(self._play_before)
        self.after_btn.clicked.connect(self._play_after)
        self.stop_btn.clicked.connect(self.player.stop)
        self._set_enabled(False)

    def retranslate(self) -> None:
        self.empty.setText(t("compare_empty"))
        self.metrics.setHorizontalHeaderLabels([t("col_metric"), t("col_before"), t("col_after")])
        self.before_btn.setText(t("play_before"))
        self.after_btn.setText(t("play_after"))
        self.stop_btn.setText(t("stop_play"))

    def set_repairs(self, repairs: list[RepairResult]) -> None:
        self._repairs = [item for item in repairs if item.written]
        self.files.blockSignals(True)
        self.files.clear()
        for item in self._repairs:
            self.files.addItem(item.file)
        self.files.blockSignals(False)
        has = bool(self._repairs)
        self.empty.setVisible(not has)
        self._set_enabled(has)
        if has:
            self._show_current()

    def select_file(self, relative: str) -> None:
        index = self.files.findText(relative)
        if index >= 0:
            self.files.setCurrentIndex(index)

    def _set_enabled(self, enabled: bool) -> None:
        self.files.setEnabled(enabled)
        self.before_btn.setEnabled(enabled)
        self.after_btn.setEnabled(enabled)
        self.stop_btn.setEnabled(enabled)
        self.wave.setVisible(enabled)
        self.metrics.setVisible(enabled)

    def _current(self) -> RepairResult | None:
        index = self.files.currentIndex()
        if index < 0 or index >= len(self._repairs):
            return None
        return self._repairs[index]

    def _show_current(self) -> None:
        item = self._current()
        if item is None:
            return
        before_path = Path(item.source)
        after_path = Path(item.output) if item.output else None
        try:
            before_peaks = waveform_peaks(before_path)
        except Exception:
            before_peaks = None
        try:
            after_peaks = waveform_peaks(after_path) if after_path else None
        except Exception:
            after_peaks = None
        self.wave.set_peaks(before_peaks, after_peaks)
        keys = [
            ("metric_rate", "sample_rate"),
            ("metric_depth", "bit_depth"),
            ("metric_channels", "channels"),
            ("metric_duration", "duration_s"),
            ("metric_lufs", "loudness_lufs"),
            ("metric_peak", "peak"),
            ("metric_clip", "clipped_fraction"),
            ("metric_snr", "snr_db"),
        ]
        self.metrics.setRowCount(len(keys) + 1)
        self.metrics.setItem(0, 0, QTableWidgetItem(t("col_operation")))
        self.metrics.setItem(0, 1, QTableWidgetItem(", ".join(action.operation for action in item.actions)))
        self.metrics.setItem(0, 2, QTableWidgetItem(t("written") if item.written else t("skipped")))
        for row, (label, key) in enumerate(keys, start=1):
            self.metrics.setItem(row, 0, QTableWidgetItem(t(label)))
            self.metrics.setItem(row, 1, QTableWidgetItem(_fmt(item.before.get(key))))
            self.metrics.setItem(row, 2, QTableWidgetItem(_fmt(item.after.get(key))))

    def _play_before(self) -> None:
        item = self._current()
        if item:
            self.player.play(Path(item.source))

    def _play_after(self) -> None:
        item = self._current()
        if item and item.output:
            self.player.play(Path(item.output))


class SpecPanel(QWidget):
    spec_edited = Signal(dict)

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        self.tabs = QTabWidget()
        form_page = QWidget()
        form = QFormLayout(form_page)
        form.setContentsMargins(6, 6, 6, 6)
        form.setSpacing(4)
        self.name = QLineEdit()
        self.sample_rate = QSpinBox()
        self.sample_rate.setRange(8000, 192000)
        self.allowed_rates = QLineEdit()
        self.bit_depth = QSpinBox()
        self.bit_depth.setRange(8, 32)
        self.allowed_depths = QLineEdit()
        self.formats = QLineEdit()
        self.target_lufs = QDoubleSpinBox()
        self.target_lufs.setRange(-70, 0)
        self.target_lufs.setDecimals(1)
        self.tol_lu = QDoubleSpinBox()
        self.tol_lu.setRange(0, 40)
        self.peak = QDoubleSpinBox()
        self.peak.setRange(-24, 0)
        self.spread = QDoubleSpinBox()
        self.spread.setRange(0, 40)
        self.lead = QDoubleSpinBox()
        self.lead.setRange(0, 10)
        self.lead.setDecimals(3)
        self.trail = QDoubleSpinBox()
        self.trail.setRange(0, 10)
        self.trail.setDecimals(3)
        self.internal = QDoubleSpinBox()
        self.internal.setRange(0, 30)
        self.internal.setDecimals(3)
        self.clip_frac = QDoubleSpinBox()
        self.clip_frac.setRange(0, 1)
        self.clip_frac.setDecimals(4)
        self.noise_floor = QDoubleSpinBox()
        self.noise_floor.setRange(-120, 0)
        self.snr = QDoubleSpinBox()
        self.snr.setRange(0, 80)
        self.hum = QCheckBox()
        self._labels = {
            "spec_name": QLabel(),
            "spec_sample_rate": QLabel(),
            "spec_allowed_rates": QLabel(),
            "spec_bit_depth": QLabel(),
            "spec_allowed_depths": QLabel(),
            "spec_formats": QLabel(),
            "spec_target_lufs": QLabel(),
            "spec_tol_lu": QLabel(),
            "spec_peak": QLabel(),
            "spec_spread": QLabel(),
            "spec_lead": QLabel(),
            "spec_trail": QLabel(),
            "spec_internal": QLabel(),
            "spec_clip_frac": QLabel(),
            "spec_noise_floor": QLabel(),
            "spec_snr": QLabel(),
            "spec_hum": QLabel(),
        }
        form.addRow(self._labels["spec_name"], self.name)
        form.addRow(self._labels["spec_sample_rate"], self.sample_rate)
        form.addRow(self._labels["spec_allowed_rates"], self.allowed_rates)
        form.addRow(self._labels["spec_bit_depth"], self.bit_depth)
        form.addRow(self._labels["spec_allowed_depths"], self.allowed_depths)
        form.addRow(self._labels["spec_formats"], self.formats)
        form.addRow(self._labels["spec_target_lufs"], self.target_lufs)
        form.addRow(self._labels["spec_tol_lu"], self.tol_lu)
        form.addRow(self._labels["spec_peak"], self.peak)
        form.addRow(self._labels["spec_spread"], self.spread)
        form.addRow(self._labels["spec_lead"], self.lead)
        form.addRow(self._labels["spec_trail"], self.trail)
        form.addRow(self._labels["spec_internal"], self.internal)
        form.addRow(self._labels["spec_clip_frac"], self.clip_frac)
        form.addRow(self._labels["spec_noise_floor"], self.noise_floor)
        form.addRow(self._labels["spec_snr"], self.snr)
        form.addRow(self._labels["spec_hum"], self.hum)
        json_page = QWidget()
        json_layout = QVBoxLayout(json_page)
        json_layout.setContentsMargins(4, 4, 4, 4)
        self.json_edit = QPlainTextEdit()
        json_buttons = QHBoxLayout()
        self.apply_json_btn = QPushButton()
        self.reset_btn = QPushButton()
        json_buttons.addWidget(self.apply_json_btn)
        json_buttons.addWidget(self.reset_btn)
        json_buttons.addStretch(1)
        json_layout.addWidget(self.json_edit)
        json_layout.addLayout(json_buttons)
        self.tabs.addTab(form_page, "")
        self.tabs.addTab(json_page, "")
        layout.addWidget(self.tabs)
        self._loading = False
        for widget in (
            self.name, self.allowed_rates, self.allowed_depths, self.formats,
        ):
            widget.editingFinished.connect(self._emit_form)
        for widget in (
            self.sample_rate, self.bit_depth, self.target_lufs, self.tol_lu, self.peak,
            self.spread, self.lead, self.trail, self.internal, self.clip_frac,
            self.noise_floor, self.snr,
        ):
            widget.valueChanged.connect(self._emit_form)
        self.hum.toggled.connect(self._emit_form)
        self.apply_json_btn.clicked.connect(self._apply_json)
        self.retranslate()

    def retranslate(self) -> None:
        for key, label in self._labels.items():
            label.setText(t(key))
        self.tabs.setTabText(0, t("spec_form"))
        self.tabs.setTabText(1, t("spec_json"))
        self.apply_json_btn.setText(t("spec_apply"))
        self.reset_btn.setText(t("spec_reset"))

    def load_spec(self, spec: dict) -> None:
        self._loading = True
        self.name.setText(str(spec.get("name") or ""))
        self.sample_rate.setValue(int(spec.get("sample_rate") or 48000))
        self.allowed_rates.setText(", ".join(str(x) for x in spec.get("allowed_sample_rates") or []))
        self.bit_depth.setValue(int(spec.get("bit_depth") or 16))
        self.allowed_depths.setText(", ".join(str(x) for x in spec.get("allowed_bit_depths") or []))
        self.formats.setText(", ".join(str(x) for x in spec.get("allowed_formats") or []))
        loud = spec.get("loudness") or {}
        self.target_lufs.setValue(float(loud.get("target_lufs", -16)))
        self.tol_lu.setValue(float(loud.get("tolerance_lu", 4)))
        self.peak.setValue(float(loud.get("peak_dbfs", -1)))
        self.spread.setValue(float(loud.get("library_spread_lu", 8)))
        silence = spec.get("silence") or {}
        self.lead.setValue(float(silence.get("max_leading_s", 0.08)))
        self.trail.setValue(float(silence.get("max_trailing_s", 0.12)))
        self.internal.setValue(float(silence.get("max_internal_s", 0.35)))
        clip = spec.get("clipping") or {}
        self.clip_frac.setValue(float(clip.get("fraction", 0.002)))
        noise = spec.get("noise") or {}
        self.noise_floor.setValue(float(noise.get("max_noise_floor_dbfs", -48)))
        self.snr.setValue(float(noise.get("min_snr_db", 18)))
        self.hum.setChecked(bool(noise.get("hum", True)))
        self.json_edit.setPlainText(json.dumps(spec, ensure_ascii=False, indent=2))
        self._loading = False

    def current_form_spec(self, base: dict) -> dict:
        spec = json.loads(json.dumps(base))
        spec["name"] = self.name.text().strip() or spec.get("name")
        spec["sample_rate"] = int(self.sample_rate.value())
        spec["allowed_sample_rates"] = _parse_int_list(self.allowed_rates.text(), [spec["sample_rate"]])
        spec["bit_depth"] = int(self.bit_depth.value())
        spec["allowed_bit_depths"] = _parse_int_list(self.allowed_depths.text(), [spec["bit_depth"]])
        spec["allowed_formats"] = [item.strip() for item in self.formats.text().split(",") if item.strip()]
        spec.setdefault("loudness", {})
        spec["loudness"]["target_lufs"] = float(self.target_lufs.value())
        spec["loudness"]["tolerance_lu"] = float(self.tol_lu.value())
        spec["loudness"]["peak_dbfs"] = float(self.peak.value())
        spec["loudness"]["library_spread_lu"] = float(self.spread.value())
        spec.setdefault("silence", {})
        spec["silence"]["max_leading_s"] = float(self.lead.value())
        spec["silence"]["max_trailing_s"] = float(self.trail.value())
        spec["silence"]["max_internal_s"] = float(self.internal.value())
        spec.setdefault("clipping", {})
        spec["clipping"]["fraction"] = float(self.clip_frac.value())
        spec.setdefault("noise", {})
        spec["noise"]["max_noise_floor_dbfs"] = float(self.noise_floor.value())
        spec["noise"]["min_snr_db"] = float(self.snr.value())
        spec["noise"]["hum"] = bool(self.hum.isChecked())
        return spec

    def _emit_form(self) -> None:
        if self._loading:
            return
        self.spec_edited.emit({"source": "form"})

    def _apply_json(self) -> None:
        self.spec_edited.emit({"source": "json", "text": self.json_edit.toPlainText()})


class ReportPanel(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        self.empty = QLabel(t("report_empty"))
        self.summary = QTableWidget(0, 2)
        self.summary.setHorizontalHeaderLabels([t("col_metric"), t("col_detail")])
        self.summary.verticalHeader().setVisible(False)
        self.summary.horizontalHeader().setStretchLastSection(True)
        self.counts = QTableWidget(0, 2)
        self.counts.setHorizontalHeaderLabels([t("col_code"), t("col_findings")])
        self.counts.verticalHeader().setVisible(False)
        self.counts.horizontalHeader().setStretchLastSection(True)
        self.library = QPlainTextEdit()
        self.library.setReadOnly(True)
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.addWidget(self.summary)
        splitter.addWidget(self.counts)
        splitter.addWidget(self.library)
        layout.addWidget(self.empty)
        layout.addWidget(splitter, 1)
        self._splitter = splitter
        self._splitter.hide()

    def retranslate(self) -> None:
        self.empty.setText(t("report_empty"))
        self.summary.setHorizontalHeaderLabels([t("col_metric"), t("col_detail")])
        self.counts.setHorizontalHeaderLabels([t("col_code"), t("col_findings")])

    def set_report(self, report: dict | None) -> None:
        if not report:
            self.empty.show()
            self._splitter.hide()
            return
        self.empty.hide()
        self._splitter.show()
        written = sum(1 for item in report.get("repairs", []) if item.get("written"))
        rows = [
            (t("summary_files"), str(report.get("file_count", 0))),
            (t("summary_readable"), str(report.get("readable_count", 0))),
            (t("summary_findings"), str(report.get("finding_count", 0))),
            (t("summary_repairs"), str(written)),
            (t("metric_path"), str(report.get("library_root", ""))),
        ]
        self.summary.setRowCount(len(rows))
        for index, (key, value) in enumerate(rows):
            self.summary.setItem(index, 0, QTableWidgetItem(key))
            self.summary.setItem(index, 1, QTableWidgetItem(value))
        counts = report.get("finding_counts") or {}
        self.counts.setRowCount(len(counts))
        for index, (code, count) in enumerate(sorted(counts.items())):
            self.counts.setItem(index, 0, QTableWidgetItem(code))
            self.counts.setItem(index, 1, QTableWidgetItem(str(count)))
        lines = []
        from audioqa.models import Finding
        for item in report.get("library_findings", []):
            finding = Finding(
                code=item.get("code", ""),
                severity=item.get("severity", ""),
                message=item.get("message", ""),
                file=item.get("file"),
                metrics=item.get("metrics") or {},
                repairable=bool(item.get("repairable")),
                repair=item.get("repair"),
            )
            lines.append(f"{finding.code}: {finding_message(finding)}")
        self.library.setPlainText("\n".join(lines) if lines else "-")


class PlanPanel(QWidget):
    include_changed = Signal(set)

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        self.empty = QLabel(t("plan_empty"))
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([t("include"), t("col_file"), t("col_operation"), t("col_reason")])
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setStretchLastSection(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        layout.addWidget(self.empty)
        layout.addWidget(self.table, 1)
        self.table.itemChanged.connect(self._changed)
        self._updating = False

    def retranslate(self) -> None:
        self.empty.setText(t("plan_empty"))
        self.table.setHorizontalHeaderLabels([t("include"), t("col_file"), t("col_operation"), t("col_reason")])

    def set_rows(self, rows: list[dict]) -> None:
        self._updating = True
        self.table.setRowCount(0)
        has = bool(rows)
        self.empty.setVisible(not has)
        self.table.setVisible(has)
        for row in rows:
            index = self.table.rowCount()
            self.table.insertRow(index)
            check = QTableWidgetItem()
            check.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsSelectable)
            check.setCheckState(Qt.CheckState.Checked if row["include"] else Qt.CheckState.Unchecked)
            self.table.setItem(index, 0, check)
            self.table.setItem(index, 1, QTableWidgetItem(row["file"]))
            self.table.setItem(index, 2, QTableWidgetItem(", ".join(row["operations"])))
            findings = row.get("findings") or []
            reasons = [finding_message(item) for item in findings] if findings else row["reasons"]
            self.table.setItem(index, 3, QTableWidgetItem("; ".join(reasons)))
        self.table.resizeColumnsToContents()
        self.table.setColumnWidth(1, max(180, self.table.columnWidth(1)))
        self._updating = False

    def _changed(self, item: QTableWidgetItem) -> None:
        if self._updating or item.column() != 0:
            return
        selected = set()
        for row in range(self.table.rowCount()):
            check = self.table.item(row, 0)
            name = self.table.item(row, 1)
            if check and name and check.checkState() == Qt.CheckState.Checked:
                selected.add(name.text())
        self.include_changed.emit(selected)


def _parse_int_list(text: str, fallback: list[int]) -> list[int]:
    values = []
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            values.append(int(part))
        except ValueError:
            continue
    return values or fallback
