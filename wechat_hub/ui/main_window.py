"""Main window, navigation, tray and task orchestration."""

from __future__ import annotations

import logging
import os

from PySide6.QtCore import QSettings, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QCloseEvent, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QPushButton,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, APP_NAME_EN, __version__
from .. import autostart as autostart_mod
from ..paths import app_data_dir, logs_dir, resource_path
from ..snapshots import SnapshotManager
from ..store import Store, now_iso
from ..wechat import WeChatInstall, active_wxid, bring_to_front, get_pids, scan_windows
from ..workflows import HubEngine, HubError
from ..workers import TaskWorker
from . import theme
from .pages import AccountsPage, LogsPage, QuickLoginPage, SettingsPage
from .widgets import ConfirmDialog, MessageDialog, ProgressDialog, Toast

log = logging.getLogger(__name__)


def app_icon() -> QIcon:
    p = resource_path("assets/icon.png")
    if p.is_file():
        return QIcon(str(p))
    return theme.icon("wechat", theme.ACCENT, 64, 1.6)


class MainWindow(QMainWindow):
    def __init__(self, autostart: bool = False, start_minimized: bool = False) -> None:
        super().__init__()
        self.store = Store()
        self.engine = HubEngine(self.store)
        self.install: WeChatInstall = self.engine.install
        self.worker: TaskWorker | None = None
        self.progress_dialog: ProgressDialog | None = None
        self.active_ids: set[str] = set()
        self._quitting = False
        self._tray_hint_shown = False
        self._was_autostart = autostart
        self._start_minimized = start_minimized
        self._qsettings = QSettings("WeChatHub", "WeChatHub")
        self._tray: QSystemTrayIcon | None = None

        self.setWindowTitle(f"{APP_NAME} · 微信多账号快捷登录")
        self.setWindowIcon(app_icon())
        self.setMinimumSize(1000, 680)
        self.resize(1140, 760)
        geo = self._qsettings.value("geometry")
        if geo is not None:
            try:
                self.restoreGeometry(geo)
            except Exception:
                pass

        self._build_ui()
        self._setup_tray()
        self.toast = Toast(self)

        self.timer = QTimer(self)
        self.timer.setInterval(4000)
        self.timer.timeout.connect(self.refresh_runtime)
        self.timer.start()

        QTimer.singleShot(300, self._startup)

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("Root")
        lay = QHBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # sidebar
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(226)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(16, 20, 16, 16)
        sl.setSpacing(6)

        brand = QHBoxLayout()
        brand.setSpacing(10)
        logo = QLabel()
        logo.setFixedSize(42, 42)
        logo.setPixmap(app_icon().pixmap(42, 42))
        brand.addWidget(logo)
        bcol = QVBoxLayout()
        bcol.setSpacing(0)
        bt = QLabel(APP_NAME)
        bt.setObjectName("BrandTitle")
        bs = QLabel("WECHAT HUB")
        bs.setObjectName("BrandSub")
        bcol.addWidget(bt)
        bcol.addWidget(bs)
        brand.addLayout(bcol, 1)
        sl.addLayout(brand)
        sl.addSpacing(18)

        section = QLabel("工作台")
        section.setObjectName("SideSection")
        sl.addWidget(section)

        self.nav_buttons: list[QPushButton] = []
        nav_items = [
            ("users", "账号管理"),
            ("bolt", "快捷登录"),
            ("sliders", "设置"),
            ("logs", "运行日志"),
        ]
        for i, (icon_name, text) in enumerate(nav_items):
            btn = QPushButton(text)
            btn.setObjectName("Nav")
            btn.setCheckable(True)
            btn.setAutoExclusive(True)
            btn.setIcon(theme.icon(icon_name, theme.SIDEBAR_TEXT, 18))
            btn.setIconSize(QSize(18, 18))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, idx=i: self.switch_page(idx))
            self.nav_buttons.append(btn)
            sl.addWidget(btn)

        sl.addStretch(1)

        status = QFrame()
        status.setObjectName("SideStatus")
        stl = QHBoxLayout(status)
        stl.setContentsMargins(12, 10, 10, 10)
        stl.setSpacing(9)
        self.side_dot = QLabel()
        self.side_dot.setFixedSize(8, 8)
        self.side_dot.setStyleSheet("background: #5F8274; border-radius: 4px;")
        stl.addWidget(self.side_dot, 0, Qt.AlignmentFlag.AlignTop)
        scol = QVBoxLayout()
        scol.setSpacing(2)
        self.side_title = QLabel("微信")
        self.side_title.setObjectName("SideStatusTitle")
        self.side_sub = QLabel("未登录")
        self.side_sub.setObjectName("SideStatusSub")
        scol.addWidget(self.side_title)
        scol.addWidget(self.side_sub)
        stl.addLayout(scol, 1)
        sl.addWidget(status)
        sl.addSpacing(4)
        ver = QLabel(f"v{__version__} · 本地加密保存")
        ver.setStyleSheet("color: #5F8274; font-size: 11px;")
        ver.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sl.addWidget(ver)

        # pages
        self.stack = QStackedWidget()
        self.accounts_page = AccountsPage()
        self.quick_page = QuickLoginPage()
        self.settings_page = SettingsPage()
        self.logs_page = LogsPage()
        for page in (self.accounts_page, self.quick_page, self.settings_page, self.logs_page):
            self.stack.addWidget(page)
        self.nav_buttons[0].setChecked(True)

        lay.addWidget(side)
        lay.addWidget(self.stack, 1)
        self.setCentralWidget(root)

        # signals
        self.accounts_page.add_requested.connect(self.add_account_flow)
        self.accounts_page.refresh_requested.connect(self.manual_refresh)
        self.accounts_page.login_requested.connect(self.login_flow)
        self.accounts_page.reauth_requested.connect(self.reauth_flow)
        self.accounts_page.rename_requested.connect(self.rename_flow)
        self.accounts_page.delete_requested.connect(self.delete_flow)
        self.quick_page.login_last_requested.connect(self.login_last)
        self.quick_page.multi_open_requested.connect(self.multi_open_flow)
        self.quick_page.go_accounts_requested.connect(lambda: self.switch_page(0))
        self.settings_page.setting_changed.connect(self.on_setting_changed)
        self.settings_page.rescan_requested.connect(self.rescan)
        self.settings_page.open_data_dir_requested.connect(lambda: self._open_path(app_data_dir()))
        self.settings_page.open_logs_requested.connect(lambda: self._open_path(logs_dir()))

    def _setup_tray(self) -> None:
        if os.environ.get("WECHAT_HUB_NO_TRAY") == "1" or not QSystemTrayIcon.isSystemTrayAvailable():
            return
        tray = QSystemTrayIcon(app_icon(), self)
        tray.setToolTip(f"{APP_NAME} · 微信多账号快捷登录")
        menu = QMenu()
        act_show = menu.addAction("显示主界面")
        act_show.triggered.connect(self.show_main)
        act_login = menu.addAction("一键登录上次账号")
        act_login.triggered.connect(self.login_last)
        act_add = menu.addAction("添加账号")
        act_add.triggered.connect(self.add_account_flow)
        menu.addSeparator()
        act_quit = menu.addAction("退出")
        act_quit.triggered.connect(self.quit_app)
        tray.setContextMenu(menu)
        tray.activated.connect(self._tray_activated)
        tray.show()
        self._tray = tray
        self._tray_menu = menu

    # ------------------------------------------------------------------
    # startup and runtime refresh
    # ------------------------------------------------------------------
    def _startup(self) -> None:
        try:
            current = autostart_mod.is_autostart_enabled()
            if bool(self.store.get("auto_start")) != current:
                self.store.set("auto_start", current)
        except Exception:
            pass
        self.refresh_runtime(force=True)
        if self._was_autostart and self.store.get("auto_login_on_boot", True):
            last = self.store.last_account()
            if last:
                log.info("Auto-start: logging in last account %s", last.get("id"))
                QTimer.singleShot(1200, self.login_last)

    def _is_busy(self) -> bool:
        worker = self.worker
        if worker is None:
            return False
        try:
            return worker.isRunning()
        except RuntimeError:
            # The C++ QThread was already deleted by deleteLater().
            self.worker = None
            return False

    def refresh_runtime(self, force: bool = False) -> None:
        if self._is_busy() and not force:
            return
        try:
            self.install = self.engine.refresh()
            pids = get_pids()
            windows = scan_windows(True) if pids else []
            main = [w for w in windows if w.is_main]
            login = [w for w in windows if w.is_login]
        except Exception:
            log.exception("Runtime refresh failed")
            pids, windows, main, login = [], [], [], []

        if not main:
            self.active_ids.clear()
        elif not self.active_ids and len(main) == 1:
            # App was restarted while one WeChat window was already online:
            # bind it to the account WeChat itself considers current, if known.
            cur = active_wxid(self.install)
            if cur and self.store.get_account(cur):
                self.active_ids.add(cur)
        accounts = self.store.accounts()
        valid_ids = {a["id"] for a in accounts}
        self.active_ids &= valid_ids
        active_accounts = [self.store.get_account(i) for i in self.active_ids if self.store.get_account(i)]
        busy = self._is_busy()

        # sidebar status
        inst = self.install
        self.side_title.setText(f"微信 {inst.version}" if inst.ok else "未检测到微信 4.x")
        if main:
            sub = f"在线 · {len(main)} 个窗口"
            color = theme.ACCENT
        elif login:
            sub = "等待登录"
            color = "#F59E0B"
        elif pids:
            sub = "启动中"
            color = "#F59E0B"
        else:
            sub = "未登录"
            color = "#5F8274"
        self.side_sub.setText(sub)
        self.side_dot.setStyleSheet(f"background: {color}; border-radius: 4px;")

        self.accounts_page.set_data(inst, accounts, set(self.active_ids), len(main), busy)
        self.quick_page.set_data(self.store, active_accounts, len(main), len(login), busy)
        snaps = SnapshotManager(inst)
        snap_count = sum(1 for a in accounts if snaps.exists(a["id"]))
        snap_bytes = sum(snaps.size_for(a["id"]) for a in accounts if snaps.exists(a["id"]))
        self.settings_page.set_data(self.store, inst, snap_count, snap_bytes)

    def switch_page(self, idx: int) -> None:
        self.stack.setCurrentIndex(idx)
        if 0 <= idx < len(self.nav_buttons):
            self.nav_buttons[idx].setChecked(True)
        if idx == 3:
            self.logs_page.refresh()

    def manual_refresh(self) -> None:
        if self._is_busy():
            self.toast.show_message("正在处理中，请稍候", "info")
            return
        self.refresh_runtime(force=True)
        self.toast.show_message("状态已刷新", "success", 1800)

    def rescan(self) -> None:
        self.engine.refresh()
        self.refresh_runtime(force=True)
        self.toast.show_message("已重新检测微信客户端", "success", 1800)

    def _open_path(self, path) -> None:
        try:
            os.startfile(str(path))
        except Exception:
            log.exception("Failed to open path %s", path)
            self.toast.show_message("打开目录失败", "error")

    # ------------------------------------------------------------------
    # task plumbing
    # ------------------------------------------------------------------
    def run_task(
        self,
        title: str,
        fn,
        on_success=None,
        on_error=None,
        cancellable: bool = False,
        show_dialog: bool = True,
    ) -> None:
        if self._is_busy():
            self.toast.show_message("正在处理中，请稍候", "info")
            return
        worker = TaskWorker(fn, self)
        self.worker = worker
        dialog = ProgressDialog(title, self, cancellable=cancellable) if show_dialog else None
        self.progress_dialog = dialog
        if dialog is not None:
            dialog.set_cancel_callback(worker.cancel)
            worker.progress.connect(dialog.set_message)
        worker.succeeded.connect(lambda result: self._task_success(result, on_success))
        worker.failed.connect(lambda msg, code: self._task_failed(msg, code, on_error))
        worker.finished.connect(worker.deleteLater)
        self.refresh_runtime(force=True)
        if dialog is not None:
            dialog.show()
        worker.start()

    def _close_progress(self) -> None:
        dlg = self.progress_dialog
        self.progress_dialog = None
        if dlg is not None:
            try:
                dlg.accept()
            except Exception:
                pass
            dlg.deleteLater()

    def _task_success(self, result, callback) -> None:
        self.worker = None
        self._close_progress()
        try:
            if callback is not None:
                callback(result)
        except Exception:
            log.exception("Success callback failed")
        finally:
            QTimer.singleShot(120, self._after_task)

    def _task_failed(self, message: str, code: str, callback) -> None:
        self.worker = None
        self._close_progress()
        try:
            if callback is not None:
                callback(message, code)
            else:
                self.toast.show_message(message, "error", 4200)
        except Exception:
            log.exception("Error callback failed")
        finally:
            QTimer.singleShot(120, self._after_task)

    def _after_task(self) -> None:
        self.refresh_runtime(force=True)

    # ------------------------------------------------------------------
    # account actions
    # ------------------------------------------------------------------
    def login_last(self) -> None:
        last = self.store.last_account()
        if not last:
            self.toast.show_message("还没有保存账号，请先添加", "info")
            self.switch_page(0)
            self.add_account_flow()
            return
        self.login_flow(last["id"])

    def login_flow(self, account_id: str) -> None:
        if self._is_busy():
            self.toast.show_message("正在处理中，请稍候", "info")
            return
        acc = self.store.get_account(account_id)
        if acc is None:
            self.toast.show_message("账号不存在", "error")
            return
        alias = acc.get("alias") or acc.get("nickname") or "微信账号"
        silent = self._was_autostart and not self.isVisible()
        pids = get_pids()
        if silent and pids:
            log.info("Auto-start login skipped: WeChat is already running")
            return
        windows = scan_windows(True) if pids else []
        main = [w for w in windows if w.is_main]
        if account_id in self.active_ids and main:
            bring_to_front(main[0].hwnd)
            self.toast.show_message(f"「{alias}」已经在线", "success", 2000)
            return
        if pids:
            if not ConfirmDialog.ask(
                self,
                "切换账号",
                f"将先关闭当前所有微信窗口（包括多开窗口），再登录「{alias}」。\n\n已保存的账号快照不受影响；未保存登录态的微信会被退出。",
                confirm_text="切换登录",
                cancel_text="取消",
                icon_name="swap",
                tone="blue",
            ):
                return

        def on_ok(result: dict) -> None:
            self.active_ids = {account_id}
            self.store.set("last_account_id", account_id)
            self.refresh_runtime(force=True)
            if silent and self._tray is not None:
                self._tray.showMessage(f"{APP_NAME} · 已自动登录", f"「{alias}」已恢复在线", QSystemTrayIcon.MessageIcon.Information, 3000)
            else:
                self.toast.show_message(f"已登录：{alias}", "success")

        def on_err(message: str, code: str) -> None:
            if silent:
                if self._tray is not None:
                    self._tray.showMessage(f"{APP_NAME} · 自动登录未完成", message, QSystemTrayIcon.MessageIcon.Warning, 5000)
                self.refresh_runtime(force=True)
            else:
                self._handle_login_failure(account_id, alias, message, code)

        self.run_task(
            "正在登录微信",
            lambda progress: self.engine.login_account(account_id, progress),
            on_success=on_ok,
            on_error=on_err,
            show_dialog=not silent,
        )

    def _handle_login_failure(self, account_id: str, alias: str, message: str, code: str) -> None:
        if code in ("reauth", "mismatch"):
            title = "登录态已失效" if code == "reauth" else "账号状态不一致"
            if ConfirmDialog.ask(
                self,
                title,
                f"{message}\n\n现在重新扫码授权「{alias}」？",
                confirm_text="重新授权",
                cancel_text="稍后",
                icon_name="warning",
                tone="amber",
            ):
                QTimer.singleShot(0, lambda: self.reauth_flow(account_id))
        else:
            MessageDialog.ask(self, "登录失败", message, icon_name="warning", tone="red", primary_text="知道了")

    def add_account_flow(self) -> None:
        if self._is_busy():
            self.toast.show_message("正在处理中，请稍候", "info")
            return
        if not self.install.ok:
            MessageDialog.ask(
                self,
                "未检测到微信 4.x",
                self.install.error or "请先安装官方微信 Windows 版（4.x），再回到这里重新检测。",
                icon_name="warning",
                tone="red",
            )
            return
        from .widgets import AddAccountDialog

        if not AddAccountDialog.ask(self):
            return
        self._start_add_or_reauth(reauth_id=None)

    def reauth_flow(self, account_id: str) -> None:
        if self._is_busy():
            self.toast.show_message("正在处理中，请稍候", "info")
            return
        acc = self.store.get_account(account_id)
        if acc is None:
            self.toast.show_message("账号不存在", "error")
            return
        alias = acc.get("alias") or acc.get("nickname") or "微信账号"
        if not ConfirmDialog.ask(
            self,
            "重新授权账号",
            f"将先关闭当前所有微信窗口，再打开扫码登录界面。\n\n请用手机微信扫码登录「{alias}」，并在手机上开启“自动登录该设备”。扫码成功后会自动保存并验证一键登录。",
            confirm_text="打开扫码窗口",
            cancel_text="取消",
            icon_name="qr",
            tone="blue",
        ):
            return
        self._start_add_or_reauth(reauth_id=account_id)

    def _start_add_or_reauth(self, reauth_id: str | None) -> None:
        def task(progress):
            worker = self.worker
            return self.engine.add_or_reauth(progress, cancel_check=(worker.is_cancelled if worker else None))

        def on_ok(result: dict) -> None:
            aid = result.get("account_id") or ""
            if aid:
                self.active_ids = {aid}
            self.refresh_runtime(force=True)
            acc = self.store.get_account(aid) if aid else None
            alias = (acc or {}).get("alias") or (acc or {}).get("nickname") or "账号"
            self.toast.show_message(f"已保存并验证通过：{alias}", "success", 3600)

        def on_err(message: str, code: str) -> None:
            if code == "cancelled":
                self.toast.show_message(message, "info", 2400)
                return
            MessageDialog.ask(self, "扫码授权未完成", message, icon_name="warning", tone="amber", primary_text="知道了")

        self.run_task("扫码授权", task, on_success=on_ok, on_error=on_err, cancellable=True)

    def multi_open_flow(self) -> None:
        if self._is_busy():
            self.toast.show_message("正在处理中，请稍候", "info")
            return
        pids = get_pids()
        windows = scan_windows(True) if pids else []
        main = [w for w in windows if w.is_main]
        if not main:
            MessageDialog.ask(
                self,
                "先登录一个账号",
                "多开窗口用于在已有一个微信在线时，再打开第二个窗口扫码登录另一个账号。\n\n请先在“账号管理”里一键登录一个账号，再回来点“多开窗口”。",
                icon_name="info",
                tone="blue",
                primary_text="去账号管理",
            )
            self.switch_page(0)
            return
        if not ConfirmDialog.ask(
            self,
            "多开一个微信窗口",
            "将打开一个新的微信窗口并切到扫码界面。请用手机扫码登录要同时在线的另一个账号。\n\n说明：多开的账号需要扫码一次；本工具保存的账号快照不会改变，已在线窗口不受影响。",
            confirm_text="打开扫码窗口",
            cancel_text="取消",
            icon_name="plus",
            tone="blue",
        ):
            return

        def on_ok(_result) -> None:
            self.refresh_runtime(force=True)
            self.toast.show_message("扫码窗口已打开，请用手机扫码", "success", 3600)

        def on_err(message: str, code: str) -> None:
            MessageDialog.ask(self, "多开失败", message, icon_name="warning", tone="red", primary_text="知道了")

        self.run_task("多开窗口", lambda progress: self.engine.multi_open(progress), on_success=on_ok, on_error=on_err)

    def rename_flow(self, account_id: str) -> None:
        acc = self.store.get_account(account_id)
        if acc is None:
            return
        current = acc.get("alias") or acc.get("nickname") or ""
        text, ok = QInputDialog.getText(
            self,
            "重命名账号",
            "给这个账号起个好记的名字（例如：工作号、生活号）：",
            QLineEdit.EchoMode.Normal,
            current,
        )
        if not ok:
            return
        alias = (text or "").strip()
        if not alias:
            self.toast.show_message("名称不能为空", "error")
            return
        if len(alias) > 24:
            alias = alias[:24]
        self.store.upsert_account({"id": account_id, "alias": alias})
        self.refresh_runtime(force=True)
        self.toast.show_message("已重命名", "success", 1800)

    def delete_flow(self, account_id: str) -> None:
        if self._is_busy():
            self.toast.show_message("正在处理中，请稍候", "info")
            return
        acc = self.store.get_account(account_id)
        if acc is None:
            return
        alias = acc.get("alias") or acc.get("nickname") or "微信账号"
        if not ConfirmDialog.ask(
            self,
            "删除账号",
            f"删除账号「{alias}」的本地加密快照和记录？\n\n不会退出当前微信，也不会删除聊天记录或微信账号数据目录。删除后想再用一键登录，需要重新扫码授权。",
            confirm_text="删除账号",
            cancel_text="取消",
            icon_name="trash",
            tone="red",
            danger=True,
        ):
            return
        try:
            SnapshotManager(self.install).remove(account_id)
        except Exception:
            log.exception("Failed to remove snapshot")
        self.store.remove_account(account_id)
        self.active_ids.discard(account_id)
        self.refresh_runtime(force=True)
        self.toast.show_message(f"已删除账号：{alias}", "success", 2400)

    # ------------------------------------------------------------------
    # settings
    # ------------------------------------------------------------------
    def on_setting_changed(self, key: str, checked: bool) -> None:
        if key == "auto_start":
            if not autostart_mod.set_autostart(checked):
                row = self.settings_page.rows.get("auto_start")
                if row is not None:
                    row.set_state(not checked)
                self.store.set("auto_start", False)
                MessageDialog.ask(
                    self,
                    "设置开机自启失败",
                    "无法写入当前用户的 Windows 启动项。请检查安全软件是否拦截了注册表修改。",
                    icon_name="warning",
                    tone="red",
                )
                return
        self.store.set(key, checked)
        self.refresh_runtime(force=True)

    # ------------------------------------------------------------------
    # tray / window lifecycle
    # ------------------------------------------------------------------
    def _tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.show_main()

    def show_main(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def quit_app(self) -> None:
        if self._is_busy():
            self.show_main()
            self.toast.show_message("正在处理中，请等待完成后再退出", "info")
            return
        self._quitting = True
        self._save_geometry()
        if self._tray is not None:
            self._tray.hide()
        QApplication.quit()

    def _save_geometry(self) -> None:
        try:
            self._qsettings.setValue("geometry", self.saveGeometry())
        except Exception:
            pass

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if hasattr(self, "toast"):
            self.toast.reposition()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        self._save_geometry()
        if self._quitting:
            event.accept()
            return
        if self.store.get("minimize_to_tray", True) and self._tray is not None:
            event.ignore()
            self.hide()
            if not self._tray_hint_shown:
                self._tray_hint_shown = True
                self._tray.showMessage(
                    f"{APP_NAME}仍在运行",
                    "已最小化到托盘，点击托盘图标可重新打开。",
                    QSystemTrayIcon.MessageIcon.Information,
                    2600,
                )
            return
        if self._is_busy():
            event.ignore()
            self.toast.show_message("正在处理中，请等待完成后再退出", "info")
            return
        event.accept()
        if self._tray is not None:
            self._tray.hide()
        QApplication.quit()
