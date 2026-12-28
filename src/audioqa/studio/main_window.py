"""Main studio window: menus, docks, workspace tabs, and job control."""
from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QAction, QCloseEvent, QDesktopServices, QKeySequence, QUndoStack
from PySide6.QtWidgets import (
    QApplication,
    QDockWidget,
    QFileDialog,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QTabWidget,
    QToolBar,
)

from audioqa import __version__
from audioqa.errors import OutputPathError
from audioqa.io import discover_audio
from audioqa.studio.dialogs import PreferencesDialog
from audioqa.studio.i18n import TR, t
from audioqa.studio.icons import icon
from audioqa.studio.panels import (
    AssetsPanel,
    ComparePanel,
    FindingsPanel,
    InspectorPanel,
    LibraryPanel,
    LogPanel,
    PlanPanel,
    ReportPanel,
    SpecPanel,
    TaskPanel,
)
from audioqa.studio.session import Session
from audioqa.studio.settings import AppSettings
from audioqa.studio.theme import apply_theme
from audioqa.studio.undo import RepairIncludeCommand, SpecReplaceCommand
from audioqa.dsp.backend import backend_status, select_backend
from audioqa.studio.v7_panels import CategoryPanel, LoopPanel, MonitorPanel, ProfilePanel
from audioqa.studio.v8_panels import BeforeAfterPanel, BenchmarkPanel, PerformancePanel
from audioqa.studio.v9_panels import ChainWorkspace, MonitorWorkspace, RecordingWorkspace
from audioqa.studio.v10_panels import AgentWorkspace
from audioqa.studio.workers import JobThread, JobWorker


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.settings = AppSettings()
        TR.set_language(self.settings.language())
        self.session = Session()
        self.session.workers = self.settings.workers()
        self.session.output = self.settings.output_dir()
        select_backend(self.settings.backend(), announce=False)
        self.undo_stack = QUndoStack(self)
        self._job: JobThread | None = None
        self._current_file: str | None = None
        self.resize(1360, 840)
        self._build_actions()
        self._build_menus()
        self._build_toolbar()
        self._build_docks()
        self._build_status()
        self._connect()
        TR.subscribe(self.retranslate)
        self.retranslate()
        self._restore_layout()
        spec_path = self.settings.last_spec()
        if spec_path and spec_path.exists():
            try:
                self.session.load_spec_file(spec_path)
            except Exception:
                pass
        self.spec_panel.load_spec(self.session.spec)
        if self.settings.remember_library():
            last = self.settings.last_library()
            if last and last.exists():
                self.open_library(last)
        self._log("info", t("ready"))
        self._refresh_status()

    def _build_actions(self) -> None:
        self.act_open = QAction(self)
        self.act_open.setShortcut(QKeySequence.StandardKey.Open)
        self.act_close = QAction(self)
        self.act_load_spec = QAction(self)
        self.act_save_spec = QAction(self)
        self.act_save_spec.setShortcut(QKeySequence.StandardKey.Save)
        self.act_save_spec_as = QAction(self)
        self.act_set_output = QAction(self)
        self.act_demo = QAction(self)
        self.act_exit = QAction(self)
        self.act_exit.setShortcut(QKeySequence.StandardKey.Quit)
        self.act_undo = self.undo_stack.createUndoAction(self)
        self.act_undo.setShortcut(QKeySequence.StandardKey.Undo)
        self.act_redo = self.undo_stack.createRedoAction(self)
        self.act_redo.setShortcut(QKeySequence.StandardKey.Redo)
        self.act_copy = QAction(self)
        self.act_copy.setShortcut(QKeySequence.StandardKey.Copy)
        self.act_find = QAction(self)
        self.act_find.setShortcut(QKeySequence.StandardKey.Find)
        self.act_prefs = QAction(self)
        self.act_scan = QAction(self)
        self.act_scan.setShortcut(QKeySequence("F5"))
        self.act_stop = QAction(self)
        self.act_stop.setShortcut(QKeySequence("Esc"))
        self.act_repair = QAction(self)
        self.act_repair.setShortcut(QKeySequence("F6"))
        self.act_repair_sel = QAction(self)
        self.act_plan = QAction(self)
        self.act_export_json = QAction(self)
        self.act_export_html = QAction(self)
        self.act_open_output = QAction(self)
        self.act_lang_en = QAction(self)
        self.act_lang_zh = QAction(self)
        self.act_ws_default = QAction(self)
        self.act_ws_scan = QAction(self)
        self.act_ws_repair = QAction(self)
        self.act_ws_compare = QAction(self)
        self.act_save_ws = QAction(self)
        self.act_reset_ws = QAction(self)
        self.act_about = QAction(self)
        self.act_play = QAction(self)
        self.act_play.setShortcut(QKeySequence("Space"))
        self.act_import_file = QAction(self)
        self.act_import_folder = QAction(self)
        self.act_theme_light = QAction(self)
        self.act_theme_dark = QAction(self)
        self.act_incremental = QAction(self)
        self.act_preview = QAction(self)

    def _build_menus(self) -> None:
        self.menu_file = self.menuBar().addMenu("")
        self.menu_recent = self.menu_file.addMenu("")
        self.menu_file.addAction(self.act_open)
        self.menu_file.addAction(self.act_import_file)
        self.menu_file.addAction(self.act_import_folder)
        self.menu_file.addMenu(self.menu_recent)
        self.menu_file.addAction(self.act_close)
        self.menu_file.addSeparator()
        self.menu_file.addAction(self.act_load_spec)
        self.menu_file.addAction(self.act_save_spec)
        self.menu_file.addAction(self.act_save_spec_as)
        self.menu_file.addAction(self.act_set_output)
        self.menu_file.addSeparator()
        self.menu_file.addAction(self.act_demo)
        self.menu_file.addSeparator()
        self.menu_file.addAction(self.act_exit)

        self.menu_edit = self.menuBar().addMenu("")
        self.menu_edit.addAction(self.act_undo)
        self.menu_edit.addAction(self.act_redo)
        self.menu_edit.addSeparator()
        self.menu_edit.addAction(self.act_copy)
        self.menu_edit.addAction(self.act_find)
        self.menu_edit.addSeparator()
        self.menu_edit.addAction(self.act_prefs)

        self.menu_view = self.menuBar().addMenu("")
        self.menu_scan = self.menuBar().addMenu("")
        self.menu_scan.addAction(self.act_scan)
        self.menu_scan.addAction(self.act_incremental)
        self.menu_scan.addAction(self.act_stop)
        self.menu_repair = self.menuBar().addMenu("")
        self.menu_repair.addAction(self.act_repair)
        self.menu_repair.addAction(self.act_repair_sel)
        self.menu_repair.addAction(self.act_plan)
        self.menu_repair.addAction(self.act_preview)
        self.menu_report = self.menuBar().addMenu("")
        self.menu_report.addAction(self.act_export_json)
        self.menu_report.addAction(self.act_export_html)
        self.menu_report.addAction(self.act_open_output)
        self.menu_tools = self.menuBar().addMenu("")
        self.menu_lang = self.menu_tools.addMenu("")
        self.menu_lang.addAction(self.act_lang_en)
        self.menu_lang.addAction(self.act_lang_zh)
        self.menu_theme = self.menu_tools.addMenu("")
        self.menu_theme.addAction(self.act_theme_light)
        self.menu_theme.addAction(self.act_theme_dark)
        self.menu_tools.addAction(self.act_prefs)
        self.menu_window = self.menuBar().addMenu("")
        self.menu_ws = self.menu_window.addMenu("")
        self.menu_ws.addAction(self.act_ws_default)
        self.menu_ws.addAction(self.act_ws_scan)
        self.menu_ws.addAction(self.act_ws_repair)
        self.menu_ws.addAction(self.act_ws_compare)
        self.menu_window.addSeparator()
        self.menu_window.addAction(self.act_save_ws)
        self.menu_window.addAction(self.act_reset_ws)
        self.menu_help = self.menuBar().addMenu("")
        self.menu_help.addAction(self.act_about)

    def _build_toolbar(self) -> None:
        self.toolbar = QToolBar()
        self.toolbar.setObjectName("mainToolbar")
        self.toolbar.setMovable(True)
        self.toolbar.setIconSize(self.toolbar.iconSize())
        self.toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.addToolBar(self.toolbar)
        self.act_open.setIcon(icon("folder"))
        self.act_scan.setIcon(icon("scan"))
        self.act_repair.setIcon(icon("repair"))
        self.act_stop.setIcon(icon("stop"))
        self.act_plan.setIcon(icon("spec"))
        self.act_prefs.setIcon(icon("prefs"))
        self.toolbar.addAction(self.act_open)
        self.toolbar.addAction(self.act_scan)
        self.toolbar.addAction(self.act_repair)
        self.toolbar.addAction(self.act_stop)
        self.toolbar.addSeparator()
        self.act_compare = QAction(self)
        self.act_compare.setIcon(icon("compare"))
        self.toolbar.addAction(self.act_compare)
        self.act_show_spec = QAction(self)
        self.act_show_spec.setIcon(icon("spec"))
        self.toolbar.addAction(self.act_show_spec)
        self.toolbar.addAction(self.act_prefs)
        self.toolbar.addAction(self.act_play)
        self.toolbar.addAction(self.act_preview)

    def _build_docks(self) -> None:
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(False)
        self.tabs.setTabsClosable(False)
        self.assets = AssetsPanel()
        self.findings = FindingsPanel()
        self.compare = ComparePanel()
        self.spec_panel = SpecPanel()
        self.report = ReportPanel()
        self.plan = PlanPanel()
        self.tabs.addTab(self.assets, "")
        self.tabs.addTab(self.findings, "")
        self.tabs.addTab(self.plan, "")
        self.tabs.addTab(self.compare, "")
        self.tabs.addTab(self.spec_panel, "")
        self.tabs.addTab(self.report, "")
        self.setCentralWidget(self.tabs)

        self.library_panel = LibraryPanel()
        self.dock_library = QDockWidget()
        self.dock_library.setObjectName("dockLibrary")
        self.dock_library.setWidget(self.library_panel)
        self.dock_library.setAllowedAreas(Qt.DockWidgetArea.AllDockWidgetAreas)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.dock_library)
        self.dock_library.setMinimumWidth(180)

        self.inspector = InspectorPanel()
        self.dock_inspector = QDockWidget()
        self.dock_inspector.setObjectName("dockInspector")
        self.dock_inspector.setWidget(self.inspector)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.dock_inspector)
        self.dock_inspector.setMinimumWidth(340)

        self.log_panel = LogPanel()
        self.dock_log = QDockWidget()
        self.dock_log.setObjectName("dockLog")
        self.dock_log.setWidget(self.log_panel)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.dock_log)

        self.task_panel = TaskPanel()
        self.dock_tasks = QDockWidget()
        self.dock_tasks.setObjectName("dockTasks")
        self.dock_tasks.setWidget(self.task_panel)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.dock_tasks)
        self.tabifyDockWidget(self.dock_log, self.dock_tasks)
        self.dock_log.raise_()

        self.category_panel = CategoryPanel()
        self.dock_categories = QDockWidget()
        self.dock_categories.setObjectName("dockCategories")
        self.dock_categories.setWidget(self.category_panel)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.dock_categories)
        self.tabifyDockWidget(self.dock_library, self.dock_categories)

        self.profile_panel = ProfilePanel()
        self.dock_profile = QDockWidget()
        self.dock_profile.setObjectName("dockProfile")
        self.dock_profile.setWidget(self.profile_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.dock_profile)
        self.tabifyDockWidget(self.dock_inspector, self.dock_profile)

        self.monitor = MonitorPanel(self.compare.player)
        self.dock_monitor = QDockWidget()
        self.dock_monitor.setObjectName("dockMonitor")
        self.dock_monitor.setWidget(self.monitor)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.dock_monitor)

        self.loop_panel = LoopPanel(self.compare.player)
        self.dock_loop = QDockWidget()
        self.dock_loop.setObjectName("dockLoop")
        self.dock_loop.setWidget(self.loop_panel)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.dock_loop)
        self.tabifyDockWidget(self.dock_monitor, self.dock_loop)
        self.dock_monitor.raise_()

        self.performance = PerformancePanel()
        self.dock_performance = QDockWidget()
        self.dock_performance.setObjectName("dockPerformance")
        self.dock_performance.setWidget(self.performance)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.dock_performance)
        self.tabifyDockWidget(self.dock_log, self.dock_performance)

        self.before_after = BeforeAfterPanel()
        self.dock_before_after = QDockWidget()
        self.dock_before_after.setObjectName("dockBeforeAfter")
        self.dock_before_after.setWidget(self.before_after)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.dock_before_after)
        self.tabifyDockWidget(self.dock_inspector, self.dock_before_after)

        self.benchmarks = BenchmarkPanel()
        self.dock_benchmarks = QDockWidget()
        self.dock_benchmarks.setObjectName("dockBenchmarks")
        self.dock_benchmarks.setWidget(self.benchmarks)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.dock_benchmarks)
        self.tabifyDockWidget(self.dock_performance, self.dock_benchmarks)

        self.realtime = MonitorWorkspace()
        self.dock_realtime = QDockWidget()
        self.dock_realtime.setObjectName("dockRealtime")
        self.dock_realtime.setWidget(self.realtime)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.dock_realtime)
        self.tabifyDockWidget(self.dock_benchmarks, self.dock_realtime)

        self.chain_panel = ChainWorkspace(self.realtime)
        self.dock_chain = QDockWidget()
        self.dock_chain.setObjectName("dockChain")
        self.dock_chain.setWidget(self.chain_panel)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.dock_chain)
        self.tabifyDockWidget(self.dock_realtime, self.dock_chain)

        self.recording_panel = RecordingWorkspace(self.realtime)
        self.dock_recording = QDockWidget()
        self.dock_recording.setObjectName("dockRecording")
        self.dock_recording.setWidget(self.recording_panel)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.dock_recording)
        self.tabifyDockWidget(self.dock_chain, self.dock_recording)

        self.agent_panel = AgentWorkspace()
        self.dock_agent = QDockWidget()
        self.dock_agent.setObjectName("dockAgent")
        self.dock_agent.setWidget(self.agent_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.dock_agent)
        self.tabifyDockWidget(self.dock_before_after, self.dock_agent)

        self.menu_view.addAction(self.dock_library.toggleViewAction())
        self.menu_view.addAction(self.dock_categories.toggleViewAction())
        self.menu_view.addAction(self.dock_inspector.toggleViewAction())
        self.menu_view.addAction(self.dock_profile.toggleViewAction())
        self.menu_view.addAction(self.dock_monitor.toggleViewAction())
        self.menu_view.addAction(self.dock_loop.toggleViewAction())
        self.menu_view.addAction(self.dock_performance.toggleViewAction())
        self.menu_view.addAction(self.dock_before_after.toggleViewAction())
        self.menu_view.addAction(self.dock_benchmarks.toggleViewAction())
        self.menu_view.addAction(self.dock_realtime.toggleViewAction())
        self.menu_view.addAction(self.dock_chain.toggleViewAction())
        self.menu_view.addAction(self.dock_recording.toggleViewAction())
        self.menu_view.addAction(self.dock_agent.toggleViewAction())
        self.menu_view.addAction(self.dock_log.toggleViewAction())
        self.menu_view.addAction(self.dock_tasks.toggleViewAction())
        self.menu_view.addAction(self.toolbar.toggleViewAction())

    def _build_status(self) -> None:
        self.status_library = QLabel()
        self.status_files = QLabel()
        self.status_findings = QLabel()
        self.status_output = QLabel()
        self.status_lang = QLabel()
        self.status_backend = QLabel()
        self.statusBar().addWidget(self.status_library, 1)
        self.statusBar().addPermanentWidget(self.status_files)
        self.statusBar().addPermanentWidget(self.status_findings)
        self.statusBar().addPermanentWidget(self.status_output)
        self.statusBar().addPermanentWidget(self.status_backend)
        self.statusBar().addPermanentWidget(self.status_lang)

    def _connect(self) -> None:
        self.act_open.triggered.connect(self.choose_library)
        self.act_close.triggered.connect(self.close_library)
        self.act_load_spec.triggered.connect(self.choose_spec)
        self.act_save_spec.triggered.connect(self.save_spec)
        self.act_save_spec_as.triggered.connect(self.save_spec_as)
        self.act_set_output.triggered.connect(self.choose_output)
        self.act_demo.triggered.connect(self.generate_demo)
        self.act_exit.triggered.connect(self.close)
        self.act_copy.triggered.connect(self.copy_current_path)
        self.act_find.triggered.connect(self.focus_find)
        self.act_prefs.triggered.connect(self.edit_preferences)
        self.act_scan.triggered.connect(self.start_scan)
        self.act_stop.triggered.connect(self.stop_task)
        self.act_repair.triggered.connect(self.start_repair)
        self.act_repair_sel.triggered.connect(self.repair_selected)
        self.act_plan.triggered.connect(lambda: self.tabs.setCurrentWidget(self.plan))
        self.act_export_json.triggered.connect(self.export_json)
        self.act_export_html.triggered.connect(self.export_html)
        self.act_open_output.triggered.connect(self.open_output_dir)
        self.act_lang_en.triggered.connect(lambda: self.set_language("en"))
        self.act_lang_zh.triggered.connect(lambda: self.set_language("zh"))
        self.act_ws_default.triggered.connect(lambda: self.apply_workspace("default"))
        self.act_ws_scan.triggered.connect(lambda: self.apply_workspace("scan"))
        self.act_ws_repair.triggered.connect(lambda: self.apply_workspace("repair"))
        self.act_ws_compare.triggered.connect(lambda: self.apply_workspace("compare"))
        self.act_save_ws.triggered.connect(self.save_workspace)
        self.act_reset_ws.triggered.connect(self.reset_workspace)
        self.act_about.triggered.connect(self.show_about)
        self.act_compare.triggered.connect(lambda: self.tabs.setCurrentWidget(self.compare))
        self.act_show_spec.triggered.connect(lambda: self.tabs.setCurrentWidget(self.spec_panel))
        self.act_play.triggered.connect(self.play_current)
        self.library_panel.file_selected.connect(self.select_file)
        self.assets.file_selected.connect(self.select_file)
        self.findings.finding_selected.connect(self.select_file)
        self.assets.context_requested.connect(self._asset_menu)
        self.findings.context_requested.connect(self._asset_menu)
        self.inspector.play_requested.connect(self.play_file)
        self.inspector.stop_btn.clicked.connect(self.compare.player.stop)
        self.spec_panel.spec_edited.connect(self._spec_edited)
        self.spec_panel.reset_btn.clicked.connect(self.reset_spec)
        self.plan.include_changed.connect(self._plan_include_changed)
        self.task_panel.cancel_requested.connect(self.stop_task)
        self.act_import_file.triggered.connect(self.import_file)
        self.act_import_folder.triggered.connect(self.choose_library)
        self.act_theme_light.triggered.connect(lambda: self.set_theme("light"))
        self.act_theme_dark.triggered.connect(lambda: self.set_theme("dark"))
        self.act_incremental.triggered.connect(self.start_incremental_scan)
        self.act_preview.triggered.connect(self.preview_repair)
        self.category_panel.type_selected.connect(self._filter_category)
        self.category_panel.classify_requested.connect(self._classify_selected)
        self.profile_panel.profile_applied.connect(self._apply_profile)

    def retranslate(self) -> None:
        self.setWindowTitle(t("app_name"))
        self.menu_file.setTitle(t("menu_file"))
        self.menu_recent.setTitle(t("open_recent"))
        self.menu_edit.setTitle(t("menu_edit"))
        self.menu_view.setTitle(t("menu_view"))
        self.menu_scan.setTitle(t("menu_scan"))
        self.menu_repair.setTitle(t("menu_repair"))
        self.menu_report.setTitle(t("menu_report"))
        self.menu_tools.setTitle(t("menu_tools"))
        self.menu_lang.setTitle(t("language"))
        self.menu_window.setTitle(t("menu_window"))
        self.menu_ws.setTitle(t("workspace"))
        self.menu_help.setTitle(t("menu_help"))
        self.act_open.setText(t("open_library"))
        self.act_import_file.setText(t("import_file"))
        self.act_import_folder.setText(t("import_folder"))
        self.act_theme_light.setText(t("theme_light"))
        self.act_theme_dark.setText(t("theme_dark"))
        self.act_incremental.setText(t("incremental_scan"))
        self.act_preview.setText(t("preview_repair"))
        self.menu_theme.setTitle(t("theme"))
        self.act_close.setText(t("close_library"))
        self.act_load_spec.setText(t("load_spec"))
        self.act_save_spec.setText(t("save_spec"))
        self.act_save_spec_as.setText(t("save_spec_as"))
        self.act_set_output.setText(t("set_output"))
        self.act_demo.setText(t("generate_demo"))
        self.act_exit.setText(t("exit"))
        self.act_undo.setText(t("undo"))
        self.act_redo.setText(t("redo"))
        self.act_copy.setText(t("copy_path"))
        self.act_find.setText(t("find"))
        self.act_prefs.setText(t("preferences"))
        self.act_scan.setText(t("scan_library"))
        self.act_stop.setText(t("stop_task"))
        self.act_repair.setText(t("repair_library"))
        self.act_repair_sel.setText(t("repair_selected"))
        self.act_plan.setText(t("repair_plan"))
        self.act_export_json.setText(t("export_json"))
        self.act_export_html.setText(t("export_html"))
        self.act_open_output.setText(t("open_output"))
        self.act_lang_en.setText(t("lang_en"))
        self.act_lang_zh.setText(t("lang_zh"))
        self.act_ws_default.setText(t("ws_default"))
        self.act_ws_scan.setText(t("ws_scan"))
        self.act_ws_repair.setText(t("ws_repair"))
        self.act_ws_compare.setText(t("ws_compare"))
        self.act_save_ws.setText(t("save_workspace"))
        self.act_reset_ws.setText(t("reset_workspace"))
        self.act_about.setText(t("about"))
        self.act_compare.setText(t("tb_compare"))
        self.act_show_spec.setText(t("tb_spec"))
        self.toolbar.setWindowTitle(t("toggle_toolbar"))
        self.dock_library.setWindowTitle(t("dock_library"))
        self.dock_inspector.setWindowTitle(t("dock_inspector"))
        self.dock_log.setWindowTitle(t("dock_log"))
        self.dock_tasks.setWindowTitle(t("dock_tasks"))
        self.dock_categories.setWindowTitle(t("dock_categories"))
        self.dock_profile.setWindowTitle(t("dock_profile"))
        self.dock_monitor.setWindowTitle(t("dock_monitor"))
        self.dock_loop.setWindowTitle(t("dock_loop"))
        self.dock_performance.setWindowTitle(t("dock_performance"))
        self.dock_before_after.setWindowTitle(t("dock_before_after"))
        self.dock_benchmarks.setWindowTitle(t("dock_benchmarks"))
        self.dock_realtime.setWindowTitle(t("dock_realtime"))
        self.dock_chain.setWindowTitle(t("dock_chain"))
        self.dock_recording.setWindowTitle(t("dock_recording"))
        self.dock_agent.setWindowTitle(t("dock_agent"))
        self.performance.retranslate()
        self.benchmarks.retranslate()
        self.realtime.retranslate()
        self.category_panel.retranslate()
        self.profile_panel.retranslate()
        self.loop_panel.retranslate()
        self.monitor.transport.retranslate()
        self.dock_library.toggleViewAction().setText(t("toggle_library"))
        self.dock_inspector.toggleViewAction().setText(t("toggle_inspector"))
        self.dock_log.toggleViewAction().setText(t("toggle_log"))
        self.dock_tasks.toggleViewAction().setText(t("toggle_tasks"))
        self.toolbar.toggleViewAction().setText(t("toggle_toolbar"))
        self.tabs.setTabText(0, t("tab_assets"))
        self.tabs.setTabText(1, t("tab_findings"))
        self.tabs.setTabText(2, t("tab_plan"))
        self.tabs.setTabText(3, t("tab_compare"))
        self.tabs.setTabText(4, t("tab_spec"))
        self.tabs.setTabText(5, t("tab_report"))
        self.library_panel.retranslate()
        self.assets.retranslate()
        self.findings.retranslate()
        self.inspector.retranslate()
        self.log_panel.retranslate()
        self.task_panel.retranslate()
        self.compare.retranslate()
        self.spec_panel.retranslate()
        self.report.retranslate()
        self.plan.retranslate()
        self._rebuild_recent()
        self._refresh_views()
        self._refresh_status()
        self.statusBar().showMessage(t("ready"))

    def choose_library(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, t("open_library_title"))
        if chosen:
            self.open_library(Path(chosen))

    def import_file(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(
            self,
            t("import_file"),
            "",
            "Audio (*.wav *.flac *.ogg *.mp3 *.aiff *.aif *.opus *.w64)",
        )
        if chosen:
            self.open_library(Path(chosen))

    def set_theme(self, name: str) -> None:
        self.settings.set_theme(name)
        apply_theme(QApplication.instance(), name)

    def start_incremental_scan(self) -> None:
        self.session.incremental = True
        if self.session.asset_library is not None and self.session.library is not None:
            self.session.asset_library.import_path(self.session.library)
            self.session.discovered = discover_audio(self.session.library, include_unsupported=True)
        self.start_scan()

    def preview_repair(self) -> None:
        rows = self.session.preview_repair()
        if not rows:
            self._log("info", t("preview_repair"))
            self.tabs.setCurrentWidget(self.plan)
            return
        lines = []
        for row in rows:
            lines.append(f"{row['file']}: {', '.join(row['operations'])}")
        QMessageBox.information(self, t("preview_repair"), "\n".join(lines[:40]))
        self.tabs.setCurrentWidget(self.plan)

    def _filter_category(self, asset_type: str) -> None:
        self.assets.model.category_filter = asset_type
        self.assets.model.set_rows(self.assets.model.rows)

    def _classify_selected(self, asset_type: str) -> None:
        if self.session.asset_library is None:
            return
        for relative in self.assets.selected_files() or ([self._current_file] if self._current_file else []):
            if relative in self.session.asset_library.records:
                self.session.asset_library.set_asset_type(relative, asset_type)
        self._refresh_views()

    def _apply_profile(self, spec: dict) -> None:
        self.undo_stack.push(SpecReplaceCommand(self.session, spec, t("apply_profile"), self._spec_changed))

    def open_library(self, path: Path) -> None:
        try:
            count = self.session.open_library(path)
        except FileNotFoundError:
            self._error(t("library_missing"))
            return
        except Exception as error:
            self._error(str(error))
            return
        self.settings.set_last_library(path)
        self.settings.add_recent(path)
        if self.session.output is None:
            self.session.output = self.settings.output_dir()
        try:
            if self.session.output:
                self.session.set_output(self.session.output)
        except OutputPathError:
            fallback = Path.home() / "AudioQA" / "runs" / path.name
            self.session.output = fallback
            self.settings.set_output_dir(fallback)
        self._log("info", t("library_opened", path=str(path), count=count))
        self._refresh_views()
        self._refresh_status()
        self._rebuild_recent()

    def close_library(self) -> None:
        self.session.close_library()
        self.settings.set_last_library(None)
        self._current_file = None
        self._log("info", t("library_closed"))
        self._refresh_views()
        self._refresh_status()

    def choose_spec(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(self, t("open_spec_title"), "", t("json_files"))
        if not chosen:
            return
        try:
            self.session.load_spec_file(Path(chosen))
        except Exception as error:
            self._error(str(error))
            return
        self.settings.set_last_spec(Path(chosen))
        self.spec_panel.load_spec(self.session.spec)
        self._log("info", t("spec_loaded", path=chosen))

    def save_spec(self) -> None:
        if self.session.spec_path is None:
            self.save_spec_as()
            return
        try:
            path = self.session.save_spec_file()
        except Exception as error:
            self._error(str(error))
            return
        self._log("info", t("spec_saved", path=str(path)))

    def save_spec_as(self) -> None:
        chosen, _ = QFileDialog.getSaveFileName(self, t("save_spec_title"), "spec.json", t("json_files"))
        if not chosen:
            return
        try:
            path = self.session.save_spec_file(Path(chosen))
        except Exception as error:
            self._error(str(error))
            return
        self.settings.set_last_spec(path)
        self._log("info", t("spec_saved", path=str(path)))

    def choose_output(self) -> None:
        start = str(self.session.output or self.settings.output_dir())
        chosen = QFileDialog.getExistingDirectory(self, t("output_title"), start)
        if not chosen:
            return
        try:
            self.session.set_output(Path(chosen))
        except OutputPathError:
            self._error(t("output_conflict"))
            return
        self.settings.set_output_dir(Path(chosen))
        self._refresh_status()

    def generate_demo(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, t("demo_title"))
        if not chosen:
            return
        self._start_job("demo", Path(chosen))

    def start_scan(self) -> None:
        if self.session.library is None:
            self._error(t("no_library"))
            return
        if not self._ensure_output():
            return
        self.session.workers = self.settings.workers()
        self._start_job("scan")

    def start_repair(self) -> None:
        if self.session.library is None:
            self._error(t("no_library"))
            return
        if not self.session.results:
            self._error(t("need_scan"))
            return
        if not self._ensure_output():
            return
        if self.settings.confirm_repair():
            answer = QMessageBox.question(
                self,
                t("confirm_repair_title"),
                t("confirm_repair", path=str(self.session.output)),
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self._start_job("repair")

    def repair_selected(self) -> None:
        files = set(self.assets.selected_files())
        if not files:
            self.start_repair()
            return
        self.undo_stack.push(RepairIncludeCommand(
            self.session, files, t("repair_selected"), self._refresh_plan
        ))
        self.start_repair()

    def stop_task(self) -> None:
        if self._job and self._job.is_running():
            self._job.worker.request_cancel()

    def export_json(self) -> None:
        if not self.session.report or self.session.output is None:
            self._error(t("report_empty"))
            return
        chosen, _ = QFileDialog.getSaveFileName(self, t("export_json_title"), "report.json", t("json_files"))
        if not chosen:
            return
        source = self.session.output / "report.json"
        shutil.copy2(source, chosen)
        self._log("info", t("report_exported", path=chosen))

    def export_html(self) -> None:
        if not self.session.report or self.session.output is None:
            self._error(t("report_empty"))
            return
        chosen, _ = QFileDialog.getSaveFileName(self, t("export_html_title"), "report.html", t("html_files"))
        if not chosen:
            return
        source = self.session.output / "report.html"
        shutil.copy2(source, chosen)
        self._log("info", t("report_exported", path=chosen))

    def open_output_dir(self) -> None:
        if self.session.output is None:
            self._error(t("need_output"))
            return
        self.session.output.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.session.output)))

    def edit_preferences(self) -> None:
        dialog = PreferencesDialog(self.settings, self)
        if dialog.exec() != PreferencesDialog.DialogCode.Accepted:
            return
        dialog.apply_to_settings()
        select_backend(self.settings.backend(), announce=False)
        self.performance.refresh()
        self.session.workers = self.settings.workers()
        try:
            self.session.set_output(self.settings.output_dir())
        except OutputPathError:
            self._error(t("output_conflict"))
        self.set_language(self.settings.language())
        self._refresh_status()

    def set_language(self, language: str) -> None:
        self.settings.set_language(language)
        TR.set_language(language)

    def apply_workspace(self, name: str) -> None:
        stored = self.settings.named_workspace(name)
        if stored is not None:
            self.restoreState(stored)
        else:
            self._preset_workspace(name)
        self.settings.set_workspace_name(name)
        self.settings.save_named_workspace(name, self.saveState())

    def save_workspace(self) -> None:
        name = self.settings.workspace_name()
        self.settings.save_named_workspace(name, self.saveState())
        self.settings.set_window_state(self.saveState())
        self._log("info", t("save_workspace"))

    def reset_workspace(self) -> None:
        self._preset_workspace("default")
        self.settings.set_workspace_name("default")

    def show_about(self) -> None:
        QMessageBox.information(self, t("about"), t("about_text", version=__version__))

    def copy_current_path(self) -> None:
        if not self._current_file or self.session.library is None:
            return
        path = self.session.library / self._current_file if self.session.library.is_dir() else self.session.library
        QApplication.clipboard().setText(str(path))
        self.statusBar().showMessage(t("copied"), 2000)

    def focus_find(self) -> None:
        self.tabs.setCurrentWidget(self.assets)
        self.assets.search.setFocus()
        self.assets.search.selectAll()

    def select_file(self, relative: str) -> None:
        self._current_file = relative
        self.library_panel.select_file(relative)
        self.assets.select_file(relative)
        self.inspector.show_file(self.session, relative)
        self.compare.select_file(relative)
        path = None
        if self.session.library is not None:
            path = self.session.library / relative if self.session.library.is_dir() else self.session.library
        self.monitor.show_file(path)
        self.loop_panel.set_file(path)

    def play_file(self, relative: str) -> None:
        if self.session.library is None:
            return
        path = self.session.library / relative if self.session.library.is_dir() else self.session.library
        if not self.compare.player.play(path):
            self._error(t("no_audio"))

    def play_current(self) -> None:
        if self._current_file:
            self.play_file(self._current_file)

    def reset_spec(self) -> None:
        from audioqa.spec import default_spec_dict
        self.undo_stack.push(SpecReplaceCommand(
            self.session, default_spec_dict(), t("spec_reset"), self._spec_changed
        ))

    def wait_for_idle(self, timeout_ms: int = 120000) -> bool:
        from PySide6.QtCore import QEventLoop, QTimer
        if self._job is None or not self._job.is_running():
            return True
        loop = QEventLoop()
        timer = QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(loop.quit)
        self._job.thread.finished.connect(loop.quit)
        timer.start(timeout_ms)
        loop.exec()
        return self._job is None or not self._job.is_running()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.session.spec_dirty:
            answer = QMessageBox.question(
                self,
                t("save_spec"),
                t("unsaved_spec"),
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
            )
            if answer == QMessageBox.StandardButton.Cancel:
                event.ignore()
                return
            if answer == QMessageBox.StandardButton.Save:
                self.save_spec()
        self.settings.set_geometry(self.saveGeometry())
        self.settings.set_window_state(self.saveState())
        self.compare.player.stop()
        self.realtime.stop_monitor()
        super().closeEvent(event)

    def _start_job(self, kind: str, demo_path: Path | None = None) -> None:
        if self._job and self._job.is_running():
            return
        worker = JobWorker(self.session, kind, demo_path)
        job = JobThread(worker)
        worker.progress.connect(self._on_progress)
        worker.finished.connect(self._on_finished)
        worker.failed.connect(self._on_failed)
        worker.cancelled.connect(self._on_cancelled)
        job.thread.finished.connect(self._clear_job)
        titles = {"scan": t("task_scan"), "repair": t("task_repair"), "demo": t("task_demo")}
        self.task_panel.start(titles.get(kind, kind))
        self.dock_tasks.raise_()
        self._log("info", titles.get(kind, kind))
        self._job = job
        job.start()

    def _on_progress(self, stage: str, done: int, total: int, name: str) -> None:
        stage_label = t("stage_scan") if stage == "scan" else t("stage_repair")
        text = t("progress_fmt", stage=stage_label, done=done, total=total, name=name)
        self.task_panel.update_progress(done, total, text)
        self.statusBar().showMessage(text)

    def _on_finished(self, payload: dict) -> None:
        kind = payload.get("kind")
        if kind == "demo":
            path = Path(payload["path"])
            self._log("info", t("demo_done", path=str(path)))
            self.open_library(path)
        elif kind == "scan":
            outcome = payload["outcome"]
            self._log("info", t("scan_done", files=outcome.report["file_count"], findings=outcome.report["finding_count"]))
            self.tabs.setCurrentWidget(self.findings if outcome.report["finding_count"] else self.assets)
        elif kind == "repair":
            outcome = payload["outcome"]
            written = sum(1 for item in outcome.repairs if item.written)
            self._log("info", t("repair_done", written=written))
            self.performance.note(t("repair_done", written=written))
            for item in outcome.repairs:
                before = getattr(item, "before", None) or getattr(item, "metrics_before", None)
                after = getattr(item, "after", None) or getattr(item, "metrics_after", None)
                if isinstance(before, dict) and isinstance(after, dict):
                    self.before_after.show_metrics(before, after)
                    break
            if self.settings.open_compare_after_repair():
                self.tabs.setCurrentWidget(self.compare)
        self.task_panel.finish()
        self.statusBar().showMessage(t("ready"), 3000)
        self._refresh_views()
        self._refresh_status()

    def _on_failed(self, message: str) -> None:
        self.task_panel.finish()
        self._log("error", t("task_failed", error=message))
        self._error(t("task_failed", error=message))

    def _on_cancelled(self) -> None:
        self.task_panel.finish()
        self._log("warning", t("task_cancelled"))
        self.statusBar().showMessage(t("task_cancelled"), 3000)

    def _clear_job(self) -> None:
        if self._job is not None:
            self._job.worker.deleteLater()
            self._job.thread.deleteLater()
        self._job = None

    def _ensure_output(self) -> bool:
        if self.session.output is None:
            self.choose_output()
        if self.session.output is None:
            self._error(t("need_output"))
            return False
        try:
            if self.session.library is not None:
                self.session.set_output(self.session.output)
        except OutputPathError:
            self._error(t("output_conflict"))
            return False
        return True

    def _spec_edited(self, payload: dict) -> None:
        if payload.get("source") == "json":
            try:
                spec = json.loads(payload.get("text") or "")
            except json.JSONDecodeError:
                self._error(t("spec_invalid"))
                return
            if not isinstance(spec, dict):
                self._error(t("spec_invalid"))
                return
        else:
            spec = self.spec_panel.current_form_spec(self.session.spec)
        if spec == self.session.spec:
            return
        self.undo_stack.push(SpecReplaceCommand(self.session, spec, t("tab_spec"), self._spec_changed))

    def _spec_changed(self) -> None:
        self.spec_panel.load_spec(self.session.spec)
        if self.session.results:
            self.session.rebuild_repair_include()
            self._refresh_plan()

    def _plan_include_changed(self, selected: set) -> None:
        self.undo_stack.push(RepairIncludeCommand(
            self.session, set(selected), t("include"), self._refresh_plan
        ))

    def _refresh_plan(self) -> None:
        self.plan.set_rows(self.session.repair_plan_rows())

    def _refresh_views(self) -> None:
        results = self.session.result_map()
        self.library_panel.populate(self.session.library, self.session.discovered, results)
        self.assets.set_session(self.session)
        self.findings.set_session(self.session)
        self.compare.set_repairs(self.session.repairs)
        self.report.set_report(self.session.report)
        self._refresh_plan()
        self.spec_panel.load_spec(self.session.spec)
        if self._current_file:
            self.inspector.show_file(self.session, self._current_file)
        else:
            self.inspector.show_file(self.session, None)
        counts: dict[str, int] = {}
        if self.session.asset_library is not None:
            for record in self.session.asset_library.records.values():
                counts[record.asset_type] = counts.get(record.asset_type, 0) + 1
        elif self.session.results:
            for item in self.session.results:
                key = item.metrics.asset_type or "SFX"
                counts[key] = counts.get(key, 0) + 1
        self.category_panel.reload_counts(counts)

    def _refresh_status(self) -> None:
        library = str(self.session.library) if self.session.library else "-"
        output = str(self.session.output) if self.session.output else "-"
        count = len(self.session.results) or len(self.session.discovered)
        self.status_library.setText(t("library_label", path=library))
        self.status_files.setText(t("files_count", count=count))
        self.status_findings.setText(t("findings_count", count=self.session.finding_count()))
        self.status_output.setText(t("output_label", path=output))
        lang = t("lang_zh") if TR.language == "zh" else t("lang_en")
        self.status_lang.setText(t("lang_label", lang=lang))
        status = backend_status()
        self.status_backend.setText(f"DSP: {status['active']}")

    def _rebuild_recent(self) -> None:
        self.menu_recent.clear()
        items = self.settings.recent_libraries()
        if not items:
            empty = QAction(t("open_recent"), self)
            empty.setEnabled(False)
            self.menu_recent.addAction(empty)
        for item in items:
            action = QAction(item, self)
            action.triggered.connect(lambda checked=False, path=item: self.open_library(Path(path)))
            self.menu_recent.addAction(action)
        self.menu_recent.addSeparator()
        clear = QAction(t("clear_recent"), self)
        clear.triggered.connect(self._clear_recent)
        self.menu_recent.addAction(clear)

    def _clear_recent(self) -> None:
        self.settings.clear_recent()
        self._rebuild_recent()

    def _asset_menu(self, relative: str) -> None:
        self.select_file(relative)
        menu = QMenu(self)
        inspect = menu.addAction(t("inspect"))
        play = menu.addAction(t("play_file"))
        copy = menu.addAction(t("copy_path"))
        menu.addSeparator()
        include = menu.addAction(t("include_repair"))
        exclude = menu.addAction(t("exclude_repair"))
        repair = menu.addAction(t("repair_this"))
        chosen = menu.exec(self.cursor().pos())
        if chosen == inspect:
            self.dock_inspector.show()
            self.inspector.show_file(self.session, relative)
        elif chosen == play:
            self.play_file(relative)
        elif chosen == copy:
            self.copy_current_path()
        elif chosen == include:
            selected = set(self.session.repair_include)
            selected.add(relative)
            self.undo_stack.push(RepairIncludeCommand(self.session, selected, t("include_repair"), self._refresh_plan))
        elif chosen == exclude:
            selected = set(self.session.repair_include)
            selected.discard(relative)
            self.undo_stack.push(RepairIncludeCommand(self.session, selected, t("exclude_repair"), self._refresh_plan))
        elif chosen == repair:
            self.undo_stack.push(RepairIncludeCommand(
                self.session, {relative}, t("repair_this"), self._refresh_plan
            ))
            self.start_repair()

    def _preset_workspace(self, name: str) -> None:
        self.dock_library.show()
        self.dock_inspector.show()
        self.dock_log.show()
        self.dock_tasks.show()
        if name == "scan":
            self.tabs.setCurrentWidget(self.findings)
            self.dock_tasks.raise_()
        elif name == "repair":
            self.tabs.setCurrentWidget(self.plan)
        elif name == "compare":
            self.tabs.setCurrentWidget(self.compare)
            self.dock_inspector.show()
        else:
            self.tabs.setCurrentWidget(self.assets)

    def _restore_layout(self) -> None:
        geometry = self.settings.geometry()
        state = self.settings.window_state()
        restored = False
        if geometry is not None:
            restored = bool(self.restoreGeometry(geometry))
        if state is not None:
            restored = bool(self.restoreState(state)) or restored
        if not restored:
            self.resizeDocks([self.dock_library, self.dock_inspector], [240, 360], Qt.Orientation.Horizontal)
            self.resizeDocks([self.dock_log], [140], Qt.Orientation.Vertical)

    def _log(self, level: str, message: str) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        self.log_panel.append(stamp, level, message)

    def _error(self, message: str) -> None:
        QMessageBox.critical(self, t("error_title"), message)
        self._log("error", message)
