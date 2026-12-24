"""Main pages: accounts, quick login, settings and logs."""

from __future__ import annotations

import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .. import __version__, APP_NAME
from ..paths import app_data_dir, logs_dir
from ..store import Store
from ..wechat import WeChatInstall, mask_wxid
from . import theme
from .widgets import AccountCard, Avatar, EmptyState, StatCard, StepCard, ToggleRow, badge, hline


def _page_root(page: QWidget, top: int = 24) -> QVBoxLayout:
    page.setObjectName("Page")
    page.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    lay = QVBoxLayout(page)
    lay.setContentsMargins(30, top, 30, 18)
    lay.setSpacing(14)
    return lay


def _header(title: str, subtitle: str) -> tuple[QHBoxLayout, QVBoxLayout]:
    row = QHBoxLayout()
    row.setSpacing(10)
    left = QVBoxLayout()
    left.setSpacing(4)
    t = QLabel(title)
    t.setObjectName("PageTitle")
    s = QLabel(subtitle)
    s.setObjectName("PageSub")
    s.setWordWrap(True)
    left.addWidget(t)
    left.addWidget(s)
    row.addLayout(left, 1)
    return row, left


def _scroll(widget: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    area.setWidget(widget)
    return area


class AccountsPage(QWidget):
    add_requested = Signal()
    refresh_requested = Signal()
    login_requested = Signal(str)
    reauth_requested = Signal(str)
    rename_requested = Signal(str)
    delete_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._sig = None
        root = _page_root(self)
        header, _left = _header("账号管理", "保存每个账号的官方登录态，一键登录、随时切换，不再反复扫码。")
        refresh = QPushButton("刷新状态")
        refresh.setObjectName("Ghost")
        refresh.setIcon(theme.icon("refresh", theme.TEXT_SOFT, 15))
        refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        refresh.clicked.connect(self.refresh_requested.emit)
        add = QPushButton("添加账号")
        add.setObjectName("Primary")
        add.setIcon(theme.icon("plus", "#FFFFFF", 16))
        add.setCursor(Qt.CursorShape.PointingHandCursor)
        add.clicked.connect(self.add_requested.emit)
        header.addWidget(refresh, 0, Qt.AlignmentFlag.AlignVCenter)
        header.addWidget(add, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(header)

        self.notice = QFrame()
        self.notice.setObjectName("Notice")
        nl = QHBoxLayout(self.notice)
        nl.setContentsMargins(12, 9, 12, 9)
        nl.setSpacing(8)
        ic = QLabel()
        ic.setPixmap(theme.pixmap("info", theme.AMBER, 17))
        self.notice_lbl = QLabel("")
        self.notice_lbl.setStyleSheet(f"color: #8A4B05; font-size: 12px;")
        self.notice_lbl.setWordWrap(True)
        nl.addWidget(ic, 0, Qt.AlignmentFlag.AlignTop)
        nl.addWidget(self.notice_lbl, 1)
        self.notice.hide()
        root.addWidget(self.notice)

        stats = QHBoxLayout()
        stats.setSpacing(12)
        self.stat_accounts = StatCard("已保存账号", "0", "加密快照 0 个", "users", "green")
        self.stat_online = StatCard("当前在线", "0", "暂无在线微信", "monitor", "blue")
        self.stat_state = StatCard("登录态状态", "待添加", "扫码一次即可保存", "shield", "purple")
        for card in (self.stat_accounts, self.stat_online, self.stat_state):
            stats.addWidget(card, 1)
        root.addLayout(stats)

        sec = QHBoxLayout()
        t = QLabel("我的账号")
        t.setObjectName("SectionTitle")
        self.section_hint = QLabel("")
        self.section_hint.setObjectName("Muted")
        sec.addWidget(t)
        sec.addWidget(self.section_hint)
        sec.addStretch(1)
        root.addLayout(sec)

        self.list_widget = QWidget()
        self.list_layout = QVBoxLayout(self.list_widget)
        self.list_layout.setContentsMargins(0, 0, 4, 0)
        self.list_layout.setSpacing(10)
        root.addWidget(_scroll(self.list_widget), 1)

        footer = QLabel("切换账号会先关闭当前微信窗口，再恢复目标账号的登录态；聊天记录与账号数据目录不会被改动。")
        footer.setObjectName("Muted")
        footer.setWordWrap(True)
        root.addWidget(footer)

    def set_data(
        self,
        install: WeChatInstall,
        accounts: list[dict],
        active_ids: set[str],
        main_count: int,
        busy: bool = False,
    ) -> None:
        active_sorted = tuple(sorted(active_ids))
        sig = (
            tuple(
                (
                    a.get("id"),
                    a.get("alias"),
                    a.get("nickname"),
                    bool(a.get("has_snapshot")),
                    a.get("last_result"),
                    a.get("snapshot_size"),
                    a.get("last_login_at"),
                    a.get("color"),
                )
                for a in accounts
            ),
            active_sorted,
            main_count,
            bool(install.legacy),
            busy,
        )
        if sig == self._sig:
            return
        self._sig = sig

        if install.legacy:
            self.notice_lbl.setText(
                f"检测到旧版微信 {install.legacy.get('version', '3.x')}，本工具只管理微信 4.x（当前 {install.version or '未检测到'}），旧版未启用。"
            )
            self.notice.show()
        else:
            self.notice.hide()

        snap_count = sum(1 for a in accounts if a.get("has_snapshot"))
        need_reauth = sum(1 for a in accounts if (not a.get("has_snapshot")) or a.get("last_result") in ("reauth", "mismatch"))
        online = len(active_ids) if active_ids else main_count
        self.stat_accounts.set_value(str(len(accounts)), f"加密快照 {snap_count} 个")
        self.stat_online.set_value(
            str(online),
            "已识别在线账号" if active_ids else ("检测到微信窗口" if main_count else "暂无在线微信"),
        )
        if not accounts:
            self.stat_state.set_value("待添加", "扫码一次即可保存")
        elif need_reauth:
            self.stat_state.set_value("需处理", f"{need_reauth} 个账号需要重新授权")
        else:
            self.stat_state.set_value("就绪", "可一键登录 / 切换")

        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        if not accounts:
            self.section_hint.setText("")
            empty = EmptyState()
            empty.add_requested.connect(self.add_requested.emit)
            self.list_layout.addWidget(empty)
            self.list_layout.addStretch(1)
            return

        self.section_hint.setText("  ·  点击右侧按钮登录或切换")
        ordered = sorted(
            accounts,
            key=lambda a: (0 if a["id"] in active_ids else 1, _neg_time(a.get("last_used_at") or a.get("created_at") or "")),
        )
        for acc in ordered:
            card = AccountCard(acc, active=acc["id"] in active_ids, busy=busy)
            card.login_requested.connect(self.login_requested.emit)
            card.reauth_requested.connect(self.reauth_requested.emit)
            card.rename_requested.connect(self.rename_requested.emit)
            card.delete_requested.connect(self.delete_requested.emit)
            self.list_layout.addWidget(card)
        self.list_layout.addStretch(1)


def _neg_time(iso: str) -> tuple:
    # Sort newest first without parsing: negate digits of a compact timestamp.
    digits = "".join(ch for ch in iso if ch.isdigit())
    try:
        return tuple(-int(ch) for ch in digits.ljust(14, "0")[:14])
    except Exception:
        return (0,)


class QuickLoginPage(QWidget):
    login_last_requested = Signal()
    multi_open_requested = Signal()
    go_accounts_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        root = _page_root(self)
        header, _ = _header("快捷登录", "电脑微信保持在线，应用和网页的微信登录就能直接确认，不用再找手机扫码。")
        root.addLayout(header)

        hero = QFrame()
        hero.setObjectName("Card")
        hl = QHBoxLayout(hero)
        hl.setContentsMargins(24, 22, 24, 22)
        hl.setSpacing(20)
        left = QVBoxLayout()
        left.setSpacing(10)
        self.hero_badge = badge("未登录", "gray")
        left.addWidget(self.hero_badge, 0, Qt.AlignmentFlag.AlignLeft)
        title = QLabel("电脑微信在线，应用和网页登录直接点确认")
        title.setStyleSheet("font-size: 20px; font-weight: 700;")
        title.setWordWrap(True)
        left.addWidget(title)
        self.status_lbl = QLabel("电脑微信当前未登录")
        self.status_lbl.setStyleSheet("font-size: 14px; font-weight: 600; color: #263B32;")
        left.addWidget(self.status_lbl)
        self.detail_lbl = QLabel("先一键登录上次账号，再打开需要微信登录的网站或客户端。")
        self.detail_lbl.setObjectName("Soft")
        self.detail_lbl.setWordWrap(True)
        left.addWidget(self.detail_lbl)
        btns = QHBoxLayout()
        btns.setSpacing(10)
        self.btn_login = QPushButton("一键登录上次账号")
        self.btn_login.setObjectName("Primary")
        self.btn_login.setIcon(theme.icon("bolt", "#FFFFFF", 16))
        self.btn_login.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_login.clicked.connect(self.login_last_requested.emit)
        self.btn_multi = QPushButton("多开窗口（需扫码）")
        self.btn_multi.setObjectName("Ghost")
        self.btn_multi.setIcon(theme.icon("plus", theme.TEXT_SOFT, 15))
        self.btn_multi.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_multi.clicked.connect(self.multi_open_requested.emit)
        self.btn_manage = QPushButton("管理账号")
        self.btn_manage.setObjectName("Ghost")
        self.btn_manage.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_manage.clicked.connect(self.go_accounts_requested.emit)
        btns.addWidget(self.btn_login)
        btns.addWidget(self.btn_multi)
        btns.addWidget(self.btn_manage)
        btns.addStretch(1)
        left.addLayout(btns)
        hl.addLayout(left, 1)

        art = QFrame()
        art.setFixedSize(150, 150)
        art.setStyleSheet(f"background: {theme.ACCENT_SOFT}; border-radius: 32px;")
        al = QVBoxLayout(art)
        al.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ic = QLabel()
        ic.setPixmap(theme.pixmap("wechat", "#058A43", 62, 1.5))
        ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        al.addWidget(ic)
        hl.addWidget(art, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addWidget(hero)

        steps_title = QLabel("三步完成快捷登录")
        steps_title.setObjectName("SectionTitle")
        root.addWidget(steps_title)
        steps = QHBoxLayout()
        steps.setSpacing(12)
        steps.addWidget(StepCard("1", "保持电脑微信在线", "在“账号管理”点“一键登录”，或开启开机自动登录上次账号。", "bolt"), 1)
        steps.addWidget(StepCard("2", "在应用或网页点微信登录", "网站、客户端会检测电脑上已登录的微信，显示快捷登录或确认弹窗。", "monitor"), 1)
        steps.addWidget(StepCard("3", "在电脑微信点确认", "无需再掏手机扫码；想换账号登录时，先回本工具切换账号。", "check"), 1)
        root.addLayout(steps)

        note = QFrame()
        note.setObjectName("NoticeBlue")
        nl = QHBoxLayout(note)
        nl.setContentsMargins(14, 12, 14, 12)
        nl.setSpacing(10)
        ni = QLabel()
        ni.setPixmap(theme.pixmap("info", theme.BLUE, 18))
        ni.setAlignment(Qt.AlignmentFlag.AlignTop)
        nl.addWidget(ni)
        nt = QLabel(
            "为什么有时还是弹扫码？第三方网站或客户端只有在电脑微信已登录时才会走快捷确认；"
            "如果微信服务端让登录态失效（改密码、长期未用、风控等），需要重新扫码授权一次。"
            "本工具不修改第三方应用，也不会替你点“确认登录”。"
        )
        nt.setObjectName("Soft")
        nt.setWordWrap(True)
        nl.addWidget(nt, 1)
        root.addWidget(note)
        root.addStretch(1)

    def set_data(
        self,
        store: Store,
        active_accounts: list[dict],
        main_count: int,
        login_count: int,
        busy: bool = False,
    ) -> None:
        last = store.last_account()
        if active_accounts:
            names = "、".join((a.get("alias") or a.get("nickname") or "微信账号") for a in active_accounts)
            extra = main_count - len(active_accounts)
            suffix = f"（另有 {extra} 个未识别窗口）" if extra > 0 else ""
            self._set_badge("微信在线", "green")
            self.status_lbl.setText(f"当前在线：{names}{suffix}")
            self.detail_lbl.setText("现在打开需要微信登录的应用或网页，点“微信登录”，在电脑微信里确认即可。")
        elif main_count > 0:
            self._set_badge("微信在线", "green")
            self.status_lbl.setText(f"检测到 {main_count} 个微信窗口正在运行")
            self.detail_lbl.setText("这些窗口不是由本工具启动的，账号归属未识别；如需绑定，请在账号管理里重新登录一次。")
        elif login_count > 0:
            self._set_badge("等待登录", "amber")
            self.status_lbl.setText("微信登录窗口已打开，但还没有进入微信")
            self.detail_lbl.setText("请在微信窗口点“进入微信”，或扫码完成登录；登录后快捷登录才会生效。")
        else:
            self._set_badge("未登录", "gray")
            self.status_lbl.setText("电脑微信当前未登录")
            self.detail_lbl.setText("先一键登录上次账号，再打开需要微信登录的网站或客户端。")
        if last:
            alias = last.get("alias") or last.get("nickname") or "微信账号"
            self.btn_login.setText(f"一键登录「{alias}」")
            self.btn_login.setEnabled(not busy)
        else:
            self.btn_login.setText("去添加第一个账号")
            self.btn_login.setEnabled(not busy)
        online = bool(active_accounts) or main_count > 0
        self.btn_multi.setEnabled(online and not busy)
        self.btn_multi.setToolTip("" if online else "先登录一个账号，再打开第二个微信窗口扫码登录其他账号")

    def _set_badge(self, text: str, tone: str) -> None:
        if self.hero_badge.text() == text and self.hero_badge.property("tone") == tone:
            return
        self.hero_badge.setText(text)
        self.hero_badge.setProperty("tone", tone)
        self.hero_badge.style().unpolish(self.hero_badge)
        self.hero_badge.style().polish(self.hero_badge)


class SettingsPage(QWidget):
    setting_changed = Signal(str, bool)
    rescan_requested = Signal()
    open_data_dir_requested = Signal()
    open_logs_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        root = _page_root(self)
        header, _ = _header("设置", "启动行为、微信客户端与本地数据。")
        root.addLayout(header)

        body = QWidget()
        bl = QVBoxLayout(body)
        bl.setContentsMargins(0, 0, 4, 0)
        bl.setSpacing(14)

        # --- startup & tray ---
        card, lay = self._section("启动与托盘", "让电脑开机后自动恢复上次账号，减少重复操作。")
        self.rows: dict[str, ToggleRow] = {}
        items = [
            ("auto_start", "开机自动启动", "登录 Windows 后自动在托盘运行本工具。"),
            ("auto_login_on_boot", "启动后自动登录上次账号", "仅在通过开机自启启动时生效：自动恢复上次账号并点击“进入微信”。"),
            ("minimize_to_tray", "关闭窗口时最小化到托盘", "点窗口右上角关闭时不退出，继续在托盘运行。"),
            ("start_minimized", "启动时最小化到托盘", "手动打开时也直接隐藏到托盘。"),
        ]
        for i, (key, title, desc) in enumerate(items):
            row = ToggleRow(title, desc)
            row.changed.connect(lambda checked, k=key: self.setting_changed.emit(k, checked))
            self.rows[key] = row
            lay.addWidget(row)
            if i < len(items) - 1:
                lay.addWidget(hline())
        bl.addWidget(card)

        # --- WeChat client ---
        card, lay = self._section("微信客户端", "只驱动官方微信 4.x，不修改微信程序文件。")
        self.wx_path = self._kv(lay, "安装路径")
        self.wx_version = self._kv(lay, "版本")
        self.wx_data = self._kv(lay, "数据目录")
        self.wx_legacy = QLabel("")
        self.wx_legacy.setObjectName("Muted")
        self.wx_legacy.setWordWrap(True)
        lay.addWidget(self.wx_legacy)
        row = QHBoxLayout()
        row.addStretch(1)
        rescan = QPushButton("重新检测")
        rescan.setObjectName("Ghost")
        rescan.setIcon(theme.icon("refresh", theme.TEXT_SOFT, 15))
        rescan.clicked.connect(self.rescan_requested.emit)
        row.addWidget(rescan)
        lay.addLayout(row)
        bl.addWidget(card)

        # --- data & security ---
        card, lay = self._section("数据与安全", "账号记录与加密快照只保存在本机。")
        self.data_dir = self._kv(lay, "数据目录")
        self.snap_summary = QLabel("")
        self.snap_summary.setObjectName("Muted")
        self.snap_summary.setWordWrap(True)
        lay.addWidget(self.snap_summary)
        sec = QFrame()
        sec.setObjectName("NoticeGreen")
        sl = QHBoxLayout(sec)
        sl.setContentsMargins(12, 10, 12, 10)
        sl.setSpacing(9)
        si = QLabel()
        si.setPixmap(theme.pixmap("shield", "#058A43", 18))
        si.setAlignment(Qt.AlignmentFlag.AlignTop)
        sl.addWidget(si)
        st = QLabel(
            "快照使用 Windows DPAPI 按当前 Windows 用户加密，只包含微信官方客户端的登录缓存与全局配置；"
            "不保存账号密码，不提取或注入会话 token，不复制聊天数据库。换 Windows 用户或换电脑后快照无法解密，需要重新扫码。"
        )
        st.setObjectName("Soft")
        st.setWordWrap(True)
        sl.addWidget(st, 1)
        lay.addWidget(sec)
        row = QHBoxLayout()
        open_data = QPushButton("打开数据目录")
        open_data.setObjectName("Ghost")
        open_data.setIcon(theme.icon("folder", theme.TEXT_SOFT, 15))
        open_data.clicked.connect(self.open_data_dir_requested.emit)
        open_logs = QPushButton("打开日志目录")
        open_logs.setObjectName("Ghost")
        open_logs.setIcon(theme.icon("logs", theme.TEXT_SOFT, 15))
        open_logs.clicked.connect(self.open_logs_requested.emit)
        row.addWidget(open_data)
        row.addWidget(open_logs)
        row.addStretch(1)
        lay.addLayout(row)
        bl.addWidget(card)

        # --- about ---
        card, lay = self._section("关于", "")
        about = QLabel(
            f"{APP_NAME} · WeChat Hub {__version__}\n"
            "用途：管理自己电脑上的多个微信账号，保存官方客户端的自动登录状态并一键切换。\n"
            "边界：首次添加或微信登录态失效时仍需手机扫码；请勿在公共电脑上保存登录态，也请勿用于批量养号、营销群发等违规场景。"
        )
        about.setObjectName("Soft")
        about.setWordWrap(True)
        lay.addWidget(about)
        bl.addWidget(card)
        bl.addStretch(1)
        root.addWidget(_scroll(body), 1)

    def _section(self, title: str, desc: str) -> tuple[QFrame, QVBoxLayout]:
        frame = QFrame()
        frame.setObjectName("Card")
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(8)
        t = QLabel(title)
        t.setStyleSheet("font-size: 14px; font-weight: 700;")
        lay.addWidget(t)
        if desc:
            d = QLabel(desc)
            d.setObjectName("Muted")
            d.setWordWrap(True)
            lay.addWidget(d)
        return frame, lay

    def _kv(self, parent_layout: QVBoxLayout, key: str) -> QLabel:
        row = QHBoxLayout()
        row.setSpacing(12)
        k = QLabel(key)
        k.setStyleSheet(f"color: {theme.MUTED}; font-size: 13px;")
        k.setFixedWidth(78)
        v = QLabel("—")
        v.setStyleSheet("font-size: 13px;")
        v.setWordWrap(True)
        v.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        row.addWidget(k, 0, Qt.AlignmentFlag.AlignTop)
        row.addWidget(v, 1)
        parent_layout.addLayout(row)
        return v

    def set_data(self, store: Store, install: WeChatInstall, snapshot_count: int, snapshot_bytes: int) -> None:
        for key, row in self.rows.items():
            row.set_state(bool(store.get(key)))
        self.wx_path.setText(install.exe or "未检测到")
        ver = install.version or "—"
        src = f"（检测来源：{install.source}）" if install.source else ""
        self.wx_version.setText(f"{ver} {src}".strip())
        self.wx_data.setText(install.xwechat_files or "未检测到")
        if install.legacy:
            self.wx_legacy.setText(f"同时检测到旧版微信 {install.legacy.get('version', '3.x')}（{install.legacy.get('exe', '')}），本工具不会管理旧版。")
            self.wx_legacy.show()
        else:
            self.wx_legacy.hide()
        self.data_dir.setText(str(app_data_dir()))
        self.snap_summary.setText(f"已保存 {snapshot_count} 个加密快照，共 {snapshot_bytes / 1024 / 1024:.2f} MB；最近 3 次切换前的现场备份会自动保留。")


class LogsPage(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        root = _page_root(self)
        header, _ = _header("运行日志", "排查登录、切换与快照问题时查看；日志不记录密码或会话内容。")
        refresh = QPushButton("刷新日志")
        refresh.setObjectName("Ghost")
        refresh.setIcon(theme.icon("refresh", theme.TEXT_SOFT, 15))
        refresh.clicked.connect(self.refresh)
        header.addWidget(refresh, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(header)
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        self.view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.view.setPlaceholderText("暂无日志")
        root.addWidget(self.view, 1)
        path_lbl = QLabel(f"日志文件：{logs_dir() / 'app.log'}")
        path_lbl.setObjectName("Muted")
        path_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        root.addWidget(path_lbl)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.refresh()

    def refresh(self) -> None:
        path = logs_dir() / "app.log"
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                lines = fh.readlines()[-400:]
            text = "".join(lines).strip() or "暂无日志"
        except FileNotFoundError:
            text = "暂无日志"
        except Exception as exc:
            text = f"读取日志失败：{exc}"
        self.view.setPlainText(text)
        bar = self.view.verticalScrollBar()
        bar.setValue(bar.maximum())
