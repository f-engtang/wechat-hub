"""Entry point for WeChat Hub (微登)."""

from __future__ import annotations

import argparse
import logging
import os
import sys

from wechat_hub.paths import APP_DIR, setup_logging

log = logging.getLogger(__name__)


def _single_instance() -> object | None:
    if os.environ.get("WECHAT_HUB_ALLOW_MULTI") == "1":
        return None
    try:
        import win32api
        import win32event
        import winerror

        handle = win32event.CreateMutex(None, False, "Local\\WeChatHub_SingleInstance")
        if win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS:
            return False
        return handle
    except Exception:
        return None


def _selftest() -> int:
    """Verify the frozen/runtime environment: UIA, DPAPI, WeChat detection."""
    import time

    from wechat_hub import wechat
    from wechat_hub.paths import app_data_dir
    from wechat_hub.snapshots import _protect, _unprotect

    lines: list[str] = []
    ok = True
    try:
        inst = wechat.detect_wechat()
        lines.append(f"wechat_ok={inst.ok} version={inst.version} data_root={inst.data_root} legacy={bool(inst.legacy)}")
        if not inst.ok:
            ok = False
    except Exception as exc:
        lines.append(f"detect_error={exc!r}")
        ok = False
    try:
        auto = wechat._uia()
        root = auto.GetRootControl()
        lines.append(f"uia_ok=True root={root.ControlTypeName}")
    except Exception as exc:
        lines.append(f"uia_error={exc!r}")
        ok = False
    try:
        blob = _protect(b"selftest-payload")
        lines.append(f"dpapi_ok={_unprotect(blob) == b'selftest-payload'}")
    except Exception as exc:
        lines.append(f"dpapi_error={exc!r}")
        ok = False
    try:
        wins = wechat.scan_windows(True)
        lines.append(f"weixin_pids={wechat.get_pids()} windows={[(w.kind, w.nickname) for w in wins]}")
    except Exception as exc:
        lines.append(f"scan_error={exc!r}")
        ok = False
    lines.append(f"time={time.strftime('%Y-%m-%d %H:%M:%S')}")
    out = app_data_dir() / "selftest.txt"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    log.info("Selftest result: %s", " | ".join(lines))
    return 0 if ok else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--autostart", action="store_true", help="started by Windows startup")
    parser.add_argument("--minimized", action="store_true", help="start minimized to tray")
    parser.add_argument("--no-tray", action="store_true", help="disable tray icon (debug)")
    parser.add_argument("--selftest", action="store_true", help="run a headless diagnostics check and exit")
    args, _unknown = parser.parse_known_args(argv)

    setup_logging()
    if args.no_tray:
        os.environ["WECHAT_HUB_NO_TRAY"] = "1"

    if args.selftest:
        return _selftest()

    mutex = _single_instance()
    if mutex is False:
        log.info("Another instance is already running; exiting")
        return 0

    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

    from wechat_hub.store import Store
    from wechat_hub.ui import theme
    from wechat_hub.ui.main_window import MainWindow

    app = QApplication(sys.argv[:1])
    app.setApplicationName("WeChat Hub")
    app.setApplicationDisplayName("微登")
    app.setOrganizationName("WeChatHub")
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    font = QFont("Microsoft YaHei UI", 10)
    app.setFont(font)
    app.setStyleSheet(theme.build_qss())

    try:
        win = MainWindow(autostart=args.autostart, start_minimized=args.minimized)
    except Exception as exc:  # pragma: no cover
        log.exception("Failed to create main window")
        QMessageBox.critical(None, "微登启动失败", f"启动时发生错误：\n{exc}\n\n日志：{os.path.join(str(APP_DIR), 'logs', 'app.log')}")
        return 1

    store = Store()
    want_minimized = args.autostart or args.minimized or bool(store.get("start_minimized"))
    tray_ok = win._tray is not None and QSystemTrayIcon.isSystemTrayAvailable()
    if want_minimized and tray_ok:
        # Startup still runs hidden; tray icon gives access to the window.
        pass
    else:
        win.show()

    log.info("WeChat Hub started (autostart=%s, minimized=%s)", args.autostart, want_minimized)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
