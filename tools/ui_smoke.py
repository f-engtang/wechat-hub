"""Render UI pages to PNG for visual inspection (dev helper)."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TMP = ROOT / ".testdata" / "ui"
if TMP.exists():
    shutil.rmtree(TMP, ignore_errors=True)
os.environ["WECHAT_HUB_DATA"] = str(TMP)
os.environ["WECHAT_HUB_NO_TRAY"] = "1"
os.environ["WECHAT_HUB_ALLOW_MULTI"] = "1"

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from wechat_hub.store import Store, now_iso  # noqa: E402
from wechat_hub.ui import theme  # noqa: E402
import wechat_hub.ui.main_window as mw  # noqa: E402
from wechat_hub.ui.main_window import MainWindow  # noqa: E402
from wechat_hub.wechat import WindowInfo  # noqa: E402

mw.get_pids = lambda: [12345]  # type: ignore[assignment]
mw.scan_windows = lambda use_uia=True: [WindowInfo(hwnd=1, pid=12345, title="微信", kind="main", rect=(0, 0, 900, 700))]  # type: ignore[assignment]

OUT = ROOT / "tools" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)


def seed(store: Store) -> None:
    store.data["accounts"] = [
        {
            "id": "wxid_wqmmgm7nbkuj22",
            "alias": "工作号",
            "nickname": "阿唐",
            "color": "#07C160",
            "has_snapshot": True,
            "snapshot_size": 184320,
            "last_result": "ok",
            "last_login_at": "2026-12-24T08:40:12",
            "last_used_at": "2026-12-24T08:40:12",
            "created_at": "2026-12-20T10:00:00",
        },
        {
            "id": "wxid_sue2po9809ox22",
            "alias": "生活号",
            "nickname": "小苏",
            "color": "#2F6FED",
            "has_snapshot": True,
            "snapshot_size": 152000,
            "last_result": "ok",
            "last_login_at": "2026-12-22T19:05:00",
            "last_used_at": "2026-12-22T19:05:00",
            "created_at": "2026-12-21T10:00:00",
        },
        {
            "id": "wxid_abcdefghijkl22",
            "alias": "客服号",
            "nickname": "客服小助手",
            "color": "#8B5CF6",
            "has_snapshot": False,
            "snapshot_size": 0,
            "last_result": "",
            "created_at": "2026-12-23T10:00:00",
        },
    ]
    store.data["settings"]["last_account_id"] = "wxid_wqmmgm7nbkuj22"
    store.save()


def main() -> None:
    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.setFont(QFont("Microsoft YaHei UI", 10))
    app.setStyleSheet(theme.build_qss())
    store = Store()
    seed(store)
    win = MainWindow()
    win.resize(1140, 760)
    win.show()
    win.active_ids = {"wxid_wqmmgm7nbkuj22"}
    # Fake one online window so the pages show the active state.
    win.refresh_runtime(force=True)
    app.processEvents()

    def shot(name: str, page: int) -> None:
        win.switch_page(page)
        win.active_ids = {"wxid_wqmmgm7nbkuj22"} if page == 0 else win.active_ids
        win.refresh_runtime(force=True)
        for _ in range(5):
            app.processEvents()
        win.grab().save(str(OUT / name))
        print("saved", name)

    shot("01_accounts.png", 0)
    shot("02_quick.png", 1)
    shot("03_settings.png", 2)
    shot("04_logs.png", 3)
    win.quit_app()


if __name__ == "__main__":
    main()
