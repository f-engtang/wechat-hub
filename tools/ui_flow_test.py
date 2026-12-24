"""Headless-ish UI flow test: add account, login and cancel using mocked engine calls."""

from __future__ import annotations

import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TMP = ROOT / ".testdata" / "uiflow"
shutil.rmtree(TMP, ignore_errors=True)
os.environ["WECHAT_HUB_DATA"] = str(TMP)
os.environ["WECHAT_HUB_NO_TRAY"] = "1"
os.environ["WECHAT_HUB_ALLOW_MULTI"] = "1"

from PySide6.QtCore import QTimer, Qt  # noqa: E402
from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QPushButton  # noqa: E402

import wechat_hub.ui.main_window as mw  # noqa: E402
from wechat_hub.ui import theme  # noqa: E402
from wechat_hub.ui.main_window import MainWindow  # noqa: E402
from wechat_hub.wechat import WindowInfo  # noqa: E402

STATE = {"online": False}
mw.get_pids = lambda: [12345] if STATE["online"] else []  # type: ignore[assignment]
mw.scan_windows = (  # type: ignore[assignment]
    lambda use_uia=True: [WindowInfo(hwnd=1, pid=12345, title="微信", kind="main", rect=(0, 0, 900, 700))]
    if STATE["online"]
    else []
)

NEW = "wxid_newtestaccount22"
OUT = ROOT / "tools" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)

app = QApplication(sys.argv[:1])
app.setStyle("Fusion")
app.setFont(QFont("Microsoft YaHei UI", 10))
app.setStyleSheet(theme.build_qss())
win = MainWindow()
win.resize(1140, 760)
win.show()


def click_modal(text: str) -> bool:
    w = QApplication.activeModalWidget()
    if isinstance(w, QDialog):
        for b in w.findChildren(QPushButton):
            if b.text() == text and b.isEnabled():
                b.click()
                return True
    return False


def fake_add(progress, wait_seconds=240, cancel_check=None):
    progress("正在模拟扫码登录…")
    time.sleep(0.9)
    win.store.upsert_account(
        {
            "id": NEW,
            "alias": "新账号",
            "nickname": "新账号昵称",
            "has_snapshot": True,
            "snapshot_size": 120000,
            "last_result": "ok",
            "last_login_at": "2026-12-24T10:20:00",
            "last_used_at": "2026-12-24T10:20:00",
            "created_at": "2026-12-24T10:20:00",
            "color": "#0EA5E9",
        }
    )
    win.store.set("last_account_id", NEW)
    STATE["online"] = True
    return {"account_id": NEW, "status": "online", "nickname": "新账号昵称"}


def fake_login(account_id, progress=None, allow_click=True):
    progress("正在模拟一键登录…")
    time.sleep(0.8)
    win.store.upsert_account({"id": account_id, "last_result": "ok", "last_login_at": "2026-12-24T10:21:00", "last_used_at": "2026-12-24T10:21:00"})
    STATE["online"] = True
    return {"account_id": account_id, "status": "online"}


win.engine.add_or_reauth = fake_add  # type: ignore[method-assign]
win.engine.login_account = fake_login  # type: ignore[method-assign]

phase = {"n": 0}
started = time.time()


def tick() -> None:
    phase["n"] += 1
    elapsed = time.time() - started
    modal = QApplication.activeModalWidget()
    if modal is not None:
        if click_modal("打开微信扫码"):
            print("clicked: 打开微信扫码", flush=True)
            return
        if click_modal("重新授权"):
            print("clicked: 重新授权", flush=True)
            return
    # After add flow completes, verify and trigger login flow.
    if elapsed > 3.0 and phase.get("login_started") is None and win.store.get_account(NEW):
        print("add flow account found; active=", win.active_ids, flush=True)
        assert NEW in win.active_ids, "add flow should mark the new account online"
        phase["login_started"] = True
        STATE["online"] = False
        win.active_ids = set()
        win.refresh_runtime(force=True)
        QTimer.singleShot(300, lambda: win.login_flow(NEW))
    if phase.get("login_started") and elapsed > 5.5:
        acc = win.store.get_account(NEW)
        print("FINAL active=", win.active_ids, "account=", bool(acc), "busy=", win._is_busy(), flush=True)
        assert NEW in win.active_ids, "login flow should mark the account online"
        assert not win._is_busy(), "worker should be cleared"
        win.grab().save(str(OUT / "05_after_flow.png"))
        win._quitting = True
        app.quit()


timer = QTimer()
timer.timeout.connect(tick)
timer.start(120)
QTimer.singleShot(500, win.add_account_flow)
QTimer.singleShot(15000, lambda: (print("TIMEOUT", flush=True), app.quit()))
app.exec()
print("done", flush=True)
