"""Background QThread worker for slow WeChat/UIA/snapshot operations."""

from __future__ import annotations

import logging
import sys
import traceback
from typing import Callable

from PySide6.QtCore import QThread, Signal

from .paths import VENDOR_DIR
from .workflows import HubError

log = logging.getLogger(__name__)


class TaskWorker(QThread):
    progress = Signal(str)
    succeeded = Signal(object)
    failed = Signal(str, str)

    def __init__(self, fn: Callable, parent=None) -> None:
        super().__init__(parent)
        self.fn = fn
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def is_cancelled(self) -> bool:
        return self._cancelled

    def run(self) -> None:  # noqa: D401
        vendor = str(VENDOR_DIR)
        if vendor not in sys.path:
            sys.path.insert(0, vendor)
        try:
            import comtypes

            comtypes.CoInitialize()
        except Exception:
            comtypes = None  # type: ignore
        try:
            result = self.fn(self._emit_progress)
            self.succeeded.emit(result)
        except HubError as exc:
            log.warning("Task failed (%s): %s", exc.code, exc)
            self.failed.emit(str(exc), exc.code)
        except Exception as exc:  # pragma: no cover - defensive
            log.error("Unhandled task error: %s\n%s", exc, traceback.format_exc())
            self.failed.emit(f"操作失败：{exc}", "generic")
        finally:
            if comtypes is not None:
                try:
                    comtypes.CoUninitialize()
                except Exception:
                    pass

    def _emit_progress(self, message: str) -> None:
        self.progress.emit(str(message))
