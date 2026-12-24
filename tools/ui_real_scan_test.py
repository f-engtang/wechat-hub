"""Real integration test: add-account dialog -> real WeChat QR window -> cancel."""

from __future__ import annotations

import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TMP = ROOT / ".testdata" / "uireal"
shutil.rmtree(TMP, ignore_errors=True)
os.environ["WECHAT_HUB_DATA"] = str(TMP)
os.environ["WECHAT_HUB_NO_TRAY"] = "1"
os.environ["WECHAT_HUB_ALLOW_MULTI"] = "1"

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QPushButton  # noqa: E402

from wechat_hub.ui import theme  # noqa: E402
from wechat_hub.ui.main_window import MainWindow  # noqa: E402
from wechat_hub.ui.widgets import ProgressDialog  # noqa: E402

OUT = ROOT / "tools" / "screenshots"
app = QApplication(sys.argv[:1])
app.setStyle("Fusion")
app.setFont(QFont("Microsoft YaHei UI", 10))
app.setStyleSheet(theme.build_qss())
win = MainWindow()
win.resize(1140, 760)
win.show()

state = {"opened": False, "cancel_clicked": False, "t0": time.time(), "done": False}


def tick() -> None:
    w = QApplication.activeModalWidget()
    if isinstance(w, ProgressDialog):
        labels = [l.text() for l in w.findChildren(QLabel)]
        joined = " ".join(labels)
        if "扫码" in joined and not state["cancel_clicked"]:
            print("progress:", joined, flush=True)
            btn = next((b for b in w.findChildren(QPushButton) if b.text() == "取消扫码" and b.isVisible()), None)
            if btn is not None:
                btn.click()
                state["cancel_clicked"] = True
                print("clicked cancel", flush=True)
    elif isinstance(w, QDialog) and not state["opened"]:
        for b in w.findChildren(QPushButton):
            if b.text() == "打开微信扫码":
                state["opened"] = True
                print("clicked add dialog confirm", flush=True)
                b.click()
                return
    if state["cancel_clicked"] and not win._is_busy() and not state["done"] and time.time() - state["t0"] > 3:
        state["done"] = True
        print("FINAL busy=", win._is_busy(), "accounts=", len(win.store.accounts()), "toast=", win.toast._text.text(), flush=True)
        win.grab().save(str(OUT / "06_after_cancel.png"))
        QTimer.singleShot(500, lambda: (setattr(win, "_quitting", True), app.quit()))
    if time.time() - state["t0"] > 45 and not state["done"]:
        print("TIMEOUT busy=", win._is_busy(), flush=True)
        state["done"] = True
        win._quitting = True
        app.quit()


timer = QTimer()
timer.timeout.connect(tick)
timer.start(150)
QTimer.singleShot(400, win.add_account_flow)
app.exec()
print("done", flush=True)
