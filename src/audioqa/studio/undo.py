"""Undo commands for specification and repair selection."""
from __future__ import annotations

from copy import deepcopy

from PySide6.QtGui import QUndoCommand

from audioqa.studio.session import Session


class SpecReplaceCommand(QUndoCommand):
    def __init__(self, session: Session, new_spec: dict, text: str, on_changed) -> None:
        super().__init__(text)
        self._session = session
        self._before = deepcopy(session.spec)
        self._after = deepcopy(new_spec)
        self._dirty_before = session.spec_dirty
        self._on_changed = on_changed

    def redo(self) -> None:
        self._session.spec = deepcopy(self._after)
        self._session.spec_dirty = True
        self._on_changed()

    def undo(self) -> None:
        self._session.spec = deepcopy(self._before)
        self._session.spec_dirty = self._dirty_before
        self._on_changed()


class RepairIncludeCommand(QUndoCommand):
    def __init__(self, session: Session, after: set[str], text: str, on_changed) -> None:
        super().__init__(text)
        self._session = session
        self._before = set(session.repair_include)
        self._after = set(after)
        self._on_changed = on_changed

    def redo(self) -> None:
        self._session.repair_include = set(self._after)
        self._on_changed()

    def undo(self) -> None:
        self._session.repair_include = set(self._before)
        self._on_changed()
