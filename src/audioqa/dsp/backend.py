"""Select the active DSP backend.

``AUDIOQA_BACKEND`` may be ``auto``, ``native``, or ``python``.
If the C++ extension cannot load, the process falls back to the Python
reference and reports the active backend.
"""
from __future__ import annotations

import os
import sys
from types import ModuleType

from audioqa.dsp import python_backend

_ACTIVE: ModuleType = python_backend
_REQUESTED = "auto"
_STATUS = {
    "requested": "auto",
    "active": "python",
    "native_available": False,
    "message": "Python reference backend",
}


def _announce(message: str) -> None:
    print(message, file=sys.stderr)


def select_backend(name: str | None = None, *, announce: bool = True) -> str:
    global _ACTIVE, _REQUESTED
    requested = (name or os.environ.get("AUDIOQA_BACKEND") or "auto").strip().lower()
    if requested not in {"auto", "native", "python"}:
        raise ValueError("backend must be auto, native, or python")
    _REQUESTED = requested
    native = None
    native_error = ""
    try:
        from audioqa.dsp import native_backend

        native = native_backend
        native_error = native_backend.LOAD_ERROR
        native_ok = bool(native_backend.NATIVE_AVAILABLE)
    except Exception as exc:
        native_ok = False
        native_error = str(exc)

    if requested == "python":
        _ACTIVE = python_backend
        _STATUS.update(
            requested=requested,
            active="python",
            native_available=native_ok,
            message="Python reference backend",
        )
    elif native_ok and native is not None:
        _ACTIVE = native
        _STATUS.update(
            requested=requested,
            active="native",
            native_available=True,
            message="Native C++ DSP backend",
        )
    else:
        _ACTIVE = python_backend
        _STATUS.update(
            requested=requested,
            active="python",
            native_available=False,
            message=f"Native backend unavailable ({native_error or 'not built'}); using Python reference",
        )
        if requested == "native" and announce:
            _announce(_STATUS["message"])
        elif requested == "auto" and announce:
            _announce(_STATUS["message"])
    if announce and _STATUS["active"] == "native":
        _announce("AudioQA DSP backend: native")
    elif announce and requested == "python":
        _announce("AudioQA DSP backend: python")
    return _STATUS["active"]


def active_backend() -> ModuleType:
    return _ACTIVE


def backend_status() -> dict:
    return dict(_STATUS)


def reload_backend(name: str | None = None) -> str:
    return select_backend(name, announce=False)


select_backend(announce=False)
