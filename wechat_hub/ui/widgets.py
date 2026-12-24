"""Reusable widgets and dialogs."""

from __future__ import annotations

import os
from typing import Callable

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QEvent,
    QPoint,
    QPropertyAnimation,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QDialog,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QMenu,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..wechat import mask_wxid
from . import theme


def badge(text: str, tone: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setObjectName("Badge")
    lbl.setProperty("tone", tone)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    return lbl


def hline() -> QFrame:
    line = QFrame()
    line.setObjectName("Divider")
    line.setFrameShape(QFrame.Shape.NoFrame)
    return line


class Avatar(QWidget):
    def __init__(self, text: str, color: str = theme.ACCENT, size: int = 52, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._text = (text or "微").strip()[:1].upper() or "微"
        self._color = QColor(color)
        self._size = size
        self.setFixedSize(size, size)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self.rect().adjusted(1, 1, -1, -1)
        grad = QLinearGradient(0, 0, self._size, self._size)
        grad.setColorAt(0.0, self._color.lighter(118))
        grad.setColorAt(1.0, self._color.darker(112))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawEllipse(rect)
        p.setPen(QColor(255, 255, 255))
        font = QFont("Microsoft YaHei UI", max(10, int(self._size * 0.34)))
        font.setBold(True)
        p.setFont(font)
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, self._text)
        p.end()


class ToggleSwitch(QAbstractButton):
    def __init__(self, parent: QWidget | None = None, checked: bool = False) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(44, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._offset = 1.0 if checked else 0.0
        self.blockSignals(True)
        self.setChecked(checked)
        self.blockSignals(False)
        self._anim = QPropertyAnimation(self, b"offset", self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animate)

    def _get_offset(self) -> float:
        return self._offset

    def _set_offset(self, value: float) -> None:
        self._offset = float(value)
        self.update()

    offset = Property(float, _get_offset, _set_offset)

    def _animate(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._offset)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def set_state(self, checked: bool) -> None:
        self.blockSignals(True)
        self.setChecked(checked)
        self.blockSignals(False)
        self._anim.stop()
        self._offset = 1.0 if checked else 0.0
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self.rect().adjusted(0, 1, 0, -1)
        track = QColor(theme.ACCENT) if self.isChecked() else QColor("#C9D8D1")
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(rect, 11, 11)
        knob = 18
        x = 3 + self._offset * (self.width() - 6 - knob)
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(int(x), 4, knob, knob)
        p.end()


class Spinner(QWidget):
    def __init__(self, parent: QWidget | None = None, size: int = 26, color: str = theme.ACCENT) -> None:
        super().__init__(parent)
        self._angle = 0
        self._color = QColor(color)
        self.setFixedSize(size, size)
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._tick)

    def _tick(self) -> None:
        self._angle = (self._angle + 12) % 360
        self.update()

    def showEvent(self, event) -> None:  # noqa: N802
        self._timer.start()
        super().showEvent(event)

    def hideEvent(self, event) -> None:  # noqa: N802
        self._timer.stop()
        super().hideEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen = QPen(self._color, 3.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        rect = self.rect().adjusted(4, 4, -4, -4)
        p.drawArc(rect, int((90 - self._angle) * 16), int(260 * 16))
        p.end()


class Toast(QFrame):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("Toast")
        self.setStyleSheet(
            "QFrame#Toast { background: #173027; border-radius: 12px; }"
            "QLabel { color: #FFFFFF; font-size: 13px; background: transparent; }"
        )
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 9, 18, 9)
        lay.setSpacing(9)
        self._icon = QLabel()
        self._icon.setFixedSize(18, 18)
        self._text = QLabel("")
        self._text.setStyleSheet("color: #FFFFFF; font-size: 13px;")
        lay.addWidget(self._icon)
        lay.addWidget(self._text)
        self._effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._effect)
        self._anim = QPropertyAnimation(self._effect, b"opacity", self)
        self._anim.setDuration(180)
        self._fading_out = False
        self._anim.finished.connect(self._on_anim_finished)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._fade_out)
        self.hide()

    def _on_anim_finished(self) -> None:
        if self._fading_out:
            self.hide()

    def show_message(self, text: str, tone: str = "success", duration: int = 3200) -> None:
        icon_name = {"success": "check", "error": "warning", "info": "info"}.get(tone, "info")
        color = {"success": "#7CE8B0", "error": "#FFB4B6", "info": "#9CC4FF"}.get(tone, "#FFFFFF")
        self._icon.setPixmap(theme.pixmap(icon_name, color, 18))
        self._text.setText(text)
        self.adjustSize()
        self.reposition()
        self._effect.setOpacity(0.0)
        self.show()
        self.raise_()
        self._anim.stop()
        self._fading_out = False
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()
        self._timer.start(duration)

    def _fade_out(self) -> None:
        self._anim.stop()
        self._fading_out = True
        self._anim.setStartValue(1.0)
        self._anim.setEndValue(0.0)
        self._anim.start()

    def reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        self.adjustSize()
        x = max(16, (parent.width() - self.width()) // 2)
        y = max(16, parent.height() - self.height() - 28)
        self.move(x, y)


class ProgressDialog(QDialog):
    def __init__(self, title: str, parent: QWidget | None = None, cancellable: bool = False) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setFixedWidth(470)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(26, 22, 26, 20)
        lay.setSpacing(10)
        row = QHBoxLayout()
        row.setSpacing(10)
        self._spinner = Spinner(size=24)
        row.addWidget(self._spinner, 0, Qt.AlignmentFlag.AlignVCenter)
        self._title = QLabel(title)
        self._title.setObjectName("DialogTitle")
        row.addWidget(self._title)
        row.addStretch(1)
        lay.addLayout(row)
        self._msg = QLabel("正在准备…")
        self._msg.setObjectName("DialogText")
        self._msg.setWordWrap(True)
        self._msg.setMinimumHeight(40)
        lay.addWidget(self._msg)
        self._bar = QProgressBar()
        self._bar.setRange(0, 0)
        self._bar.setTextVisible(False)
        lay.addWidget(self._bar)
        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        self._cancel = QPushButton("取消扫码")
        self._cancel.setObjectName("Ghost")
        self._cancel.clicked.connect(self._on_cancel)
        self._cancel.setVisible(cancellable)
        btn_row.addWidget(self._cancel)
        lay.addLayout(btn_row)
        self._cancel_cb: Callable[[], None] | None = None

    def set_cancel_callback(self, cb: Callable[[], None]) -> None:
        self._cancel_cb = cb

    def _on_cancel(self) -> None:
        self._cancel.setEnabled(False)
        self._cancel.setText("正在取消…")
        if self._cancel_cb:
            self._cancel_cb()

    def set_message(self, text: str) -> None:
        self._msg.setText(text)
        QApplication.processEvents()


class MessageDialog(QDialog):
    """Small modal message with one primary action and optional secondary action."""

    def __init__(
        self,
        parent: QWidget | None,
        title: str,
        text: str,
        icon_name: str = "info",
        tone: str = "blue",
        primary_text: str = "知道了",
        secondary_text: str = "",
        danger: bool = False,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setFixedWidth(480)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self._action = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(26, 24, 26, 20)
        lay.setSpacing(14)
        head = QHBoxLayout()
        head.setSpacing(12)
        circle = QLabel()
        circle.setFixedSize(40, 40)
        circle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bg = {"blue": theme.BLUE_SOFT, "amber": theme.AMBER_SOFT, "red": theme.RED_SOFT, "green": theme.ACCENT_SOFT}.get(tone, theme.BLUE_SOFT)
        fg = {"blue": theme.BLUE, "amber": theme.AMBER, "red": theme.RED, "green": "#058A43"}.get(tone, theme.BLUE)
        circle.setStyleSheet(f"background: {bg}; border-radius: 20px;")
        circle.setPixmap(theme.pixmap(icon_name, fg, 22))
        head.addWidget(circle)
        title_lbl = QLabel(title)
        title_lbl.setObjectName("DialogTitle")
        title_lbl.setWordWrap(True)
        head.addWidget(title_lbl, 1)
        lay.addLayout(head)
        body = QLabel(text)
        body.setObjectName("DialogText")
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(body)
        btns = QHBoxLayout()
        btns.setSpacing(10)
        btns.addStretch(1)
        if secondary_text:
            sec = QPushButton(secondary_text)
            sec.setObjectName("Ghost")
            sec.clicked.connect(self.reject)
            btns.addWidget(sec)
        pri = QPushButton(primary_text)
        pri.setObjectName("Danger" if danger else "Primary")
        pri.clicked.connect(self._accept)
        btns.addWidget(pri)
        lay.addLayout(btns)

    def _accept(self) -> None:
        self._action = True
        self.accept()

    @staticmethod
    def ask(
        parent: QWidget | None,
        title: str,
        text: str,
        icon_name: str = "info",
        tone: str = "blue",
        primary_text: str = "知道了",
        secondary_text: str = "",
        danger: bool = False,
    ) -> bool:
        dlg = MessageDialog(parent, title, text, icon_name, tone, primary_text, secondary_text, danger)
        dlg.exec()
        return dlg._action


class ConfirmDialog(MessageDialog):
    @staticmethod
    def ask(  # type: ignore[override]
        parent: QWidget | None,
        title: str,
        text: str,
        confirm_text: str = "继续",
        cancel_text: str = "取消",
        icon_name: str = "info",
        tone: str = "blue",
        danger: bool = False,
    ) -> bool:
        dlg = MessageDialog(parent, title, text, icon_name, tone, confirm_text, cancel_text, danger)
        dlg.exec()
        return dlg._action


class AddAccountDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("添加账号")
        self.setModal(True)
        self.setFixedWidth(540)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(26, 24, 26, 20)
        lay.setSpacing(14)
        head = QHBoxLayout()
        circle = QLabel()
        circle.setFixedSize(40, 40)
        circle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        circle.setStyleSheet(f"background: {theme.ACCENT_SOFT}; border-radius: 20px;")
        circle.setPixmap(theme.pixmap("qr", "#058A43", 22))
        head.addWidget(circle)
        title = QLabel("扫码一次，之后一键登录")
        title.setObjectName("DialogTitle")
        head.addWidget(title, 1)
        lay.addLayout(head)
        steps = [
            ("1", "关闭当前微信", "如微信正在运行会先退出；已保存的账号快照不受影响，未保存登录态的微信之后需重新扫码。"),
            ("2", "手机扫码登录并开启自动登录", "在手机微信上确认登录，并勾选“自动登录该设备”。"),
            ("3", "自动保存并验证", "软件会加密保存官方登录态，并立即验证一次一键登录。"),
        ]
        for num, t, d in steps:
            box = QFrame()
            box.setObjectName("StepBox")
            bl = QHBoxLayout(box)
            bl.setContentsMargins(12, 10, 12, 10)
            bl.setSpacing(10)
            n = QLabel(num)
            n.setObjectName("StepNum")
            n.setFixedSize(24, 24)
            n.setAlignment(Qt.AlignmentFlag.AlignCenter)
            bl.addWidget(n, 0, Qt.AlignmentFlag.AlignTop)
            col = QVBoxLayout()
            col.setSpacing(2)
            tl = QLabel(t)
            tl.setStyleSheet("font-size: 13px; font-weight: 600;")
            dl = QLabel(d)
            dl.setObjectName("Muted")
            dl.setWordWrap(True)
            col.addWidget(tl)
            col.addWidget(dl)
            bl.addLayout(col, 1)
            lay.addWidget(box)
        note = QLabel("说明：首次添加或微信登录态失效时仍需扫码；本工具只保存官方客户端自己的登录状态，不保存密码，不提取会话 token。")
        note.setObjectName("Muted")
        note.setWordWrap(True)
        lay.addWidget(note)
        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel = QPushButton("取消")
        cancel.setObjectName("Ghost")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("打开微信扫码")
        ok.setObjectName("Primary")
        ok.clicked.connect(self.accept)
        btns.addWidget(cancel)
        btns.addWidget(ok)
        lay.addLayout(btns)

    @staticmethod
    def ask(parent: QWidget | None = None) -> bool:
        return AddAccountDialog(parent).exec() == QDialog.DialogCode.Accepted


class StatCard(QFrame):
    def __init__(self, label: str, value: str, hint: str = "", icon_name: str = "users", tone: str = "green") -> None:
        super().__init__()
        self.setObjectName("StatCard")
        self.setMinimumHeight(92)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 13, 14, 13)
        lay.setSpacing(10)
        col = QVBoxLayout()
        col.setSpacing(2)
        lab = QLabel(label)
        lab.setObjectName("StatLabel")
        val = QLabel(value)
        val.setObjectName("StatValue")
        hint_lbl = QLabel(hint)
        hint_lbl.setObjectName("StatHint")
        self.value_lbl = val
        self.hint_lbl = hint_lbl
        col.addWidget(lab)
        col.addWidget(val)
        col.addWidget(hint_lbl)
        lay.addLayout(col, 1)
        ic = QLabel()
        ic.setFixedSize(38, 38)
        ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bg = {"green": theme.ACCENT_SOFT, "blue": theme.BLUE_SOFT, "amber": theme.AMBER_SOFT, "purple": theme.PURPLE_SOFT}.get(tone, theme.ACCENT_SOFT)
        fg = {"green": "#058A43", "blue": theme.BLUE, "amber": theme.AMBER, "purple": theme.PURPLE}.get(tone, "#058A43")
        ic.setStyleSheet(f"background: {bg}; border-radius: 12px;")
        ic.setPixmap(theme.pixmap(icon_name, fg, 20))
        lay.addWidget(ic, 0, Qt.AlignmentFlag.AlignTop)

    def set_value(self, value: str, hint: str | None = None) -> None:
        self.value_lbl.setText(value)
        if hint is not None:
            self.hint_lbl.setText(hint)


class StepCard(QFrame):
    def __init__(self, num: str, title: str, desc: str, icon_name: str = "monitor") -> None:
        super().__init__()
        self.setObjectName("Card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(8)
        top = QHBoxLayout()
        n = QLabel(num)
        n.setObjectName("StepNum")
        n.setFixedSize(26, 26)
        n.setAlignment(Qt.AlignmentFlag.AlignCenter)
        top.addWidget(n)
        top.addStretch(1)
        ic = QLabel()
        ic.setPixmap(theme.pixmap(icon_name, "#9BB3A8", 20))
        top.addWidget(ic)
        lay.addLayout(top)
        t = QLabel(title)
        t.setStyleSheet("font-size: 14px; font-weight: 700;")
        lay.addWidget(t)
        d = QLabel(desc)
        d.setObjectName("Muted")
        d.setWordWrap(True)
        d.setMinimumHeight(54)
        lay.addWidget(d)


class ToggleRow(QFrame):
    changed = Signal(bool)

    def __init__(self, title: str, desc: str, checked: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setStyleSheet("background: transparent; border: none;")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 8, 0, 8)
        lay.setSpacing(12)
        col = QVBoxLayout()
        col.setSpacing(3)
        t = QLabel(title)
        t.setStyleSheet("font-size: 13px; font-weight: 600;")
        d = QLabel(desc)
        d.setObjectName("Muted")
        d.setWordWrap(True)
        col.addWidget(t)
        col.addWidget(d)
        lay.addLayout(col, 1)
        self.switch = ToggleSwitch(checked=checked)
        self.switch.toggled.connect(self.changed.emit)
        lay.addWidget(self.switch, 0, Qt.AlignmentFlag.AlignVCenter)

    def set_state(self, checked: bool) -> None:
        self.switch.set_state(checked)


def _fmt_time(iso: str) -> str:
    if not iso:
        return "尚未登录"
    try:
        return iso.replace("T", " ")[5:16]
    except Exception:
        return iso


class AccountCard(QFrame):
    login_requested = Signal(str)
    reauth_requested = Signal(str)
    rename_requested = Signal(str)
    delete_requested = Signal(str)

    def __init__(self, account: dict, active: bool = False, busy: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.account = account
        self.account_id = account["id"]
        self.setObjectName("CardActive" if active else "Card")
        root = QHBoxLayout(self)
        root.setContentsMargins(18, 16, 14, 16)
        root.setSpacing(14)

        alias = account.get("alias") or account.get("nickname") or "微信账号"
        color = account.get("color") or theme.ACCENT
        root.addWidget(Avatar(alias, color, 54), 0, Qt.AlignmentFlag.AlignTop)

        mid = QVBoxLayout()
        mid.setSpacing(5)
        row1 = QHBoxLayout()
        row1.setSpacing(8)
        name = QLabel(alias)
        name.setStyleSheet("font-size: 15px; font-weight: 700;")
        row1.addWidget(name)
        has_snap = bool(account.get("has_snapshot"))
        last_result = account.get("last_result") or ""
        if active:
            row1.addWidget(badge("在线", "green"))
        elif not has_snap:
            row1.addWidget(badge("未保存登录态", "amber"))
        elif last_result == "reauth":
            row1.addWidget(badge("需要重新授权", "red"))
        elif last_result == "mismatch":
            row1.addWidget(badge("状态异常", "amber"))
        else:
            row1.addWidget(badge("已保存登录态", "blue"))
        row1.addStretch(1)
        mid.addLayout(row1)

        nick = account.get("nickname") or ""
        if nick and nick != alias:
            nick_lbl = QLabel(f"微信昵称：{nick}")
            nick_lbl.setObjectName("Muted")
            mid.addWidget(nick_lbl)

        meta = QHBoxLayout()
        meta.setSpacing(7)
        wx = QLabel(mask_wxid(self.account_id))
        wx.setObjectName("Muted")
        wx.setToolTip(f"微信内部标识：{self.account_id}")
        meta.addWidget(wx)
        meta.addWidget(self._dot())
        size = int(account.get("snapshot_size") or 0)
        snap_txt = f"快照 {size / 1024:.0f} KB" if size else "暂无快照"
        sl = QLabel(snap_txt)
        sl.setObjectName("Muted")
        meta.addWidget(sl)
        meta.addWidget(self._dot())
        tl = QLabel(f"上次登录 {_fmt_time(account.get('last_login_at') or '')}")
        tl.setObjectName("Muted")
        meta.addWidget(tl)
        meta.addStretch(1)
        mid.addLayout(meta)

        if last_result == "reauth":
            hint = QLabel("微信服务端已要求重新扫码，点右侧“重新授权”恢复一键登录。")
            hint.setStyleSheet(f"color: {theme.AMBER}; font-size: 12px;")
            hint.setWordWrap(True)
            mid.addWidget(hint)
        elif last_result == "mismatch":
            hint = QLabel("快照对应的账号与记录不一致，请重新授权该账号。")
            hint.setStyleSheet(f"color: {theme.AMBER}; font-size: 12px;")
            hint.setWordWrap(True)
            mid.addWidget(hint)

        root.addLayout(mid, 1)

        right = QVBoxLayout()
        right.setSpacing(7)
        primary = QPushButton()
        if active:
            primary.setText("打开窗口")
            primary.setIcon(theme.icon("monitor", "#FFFFFF", 15))
            primary.setObjectName("GhostGreen")
            primary.clicked.connect(lambda: self.login_requested.emit(self.account_id))
        elif (not has_snap) or last_result == "reauth" or last_result == "mismatch":
            primary.setText("扫码授权")
            primary.setIcon(theme.icon("qr", "#FFFFFF", 15))
            primary.setObjectName("Primary")
            primary.clicked.connect(lambda: self.reauth_requested.emit(self.account_id))
        else:
            primary.setText("一键登录")
            primary.setIcon(theme.icon("play", "#FFFFFF", 15))
            primary.setObjectName("Primary")
            primary.clicked.connect(lambda: self.login_requested.emit(self.account_id))
        primary.setCursor(Qt.CursorShape.PointingHandCursor)
        primary.setEnabled(not busy)
        primary.setMinimumWidth(112)
        right.addWidget(primary, 0, Qt.AlignmentFlag.AlignRight)

        row2 = QHBoxLayout()
        row2.setSpacing(4)
        row2.addStretch(1)
        if has_snap and not active and last_result not in ("reauth", "mismatch"):
            reauth = QPushButton("重新授权")
            reauth.setObjectName("Link")
            reauth.setCursor(Qt.CursorShape.PointingHandCursor)
            reauth.setEnabled(not busy)
            reauth.clicked.connect(lambda: self.reauth_requested.emit(self.account_id))
            row2.addWidget(reauth)
        more = QPushButton()
        more.setObjectName("More")
        more.setIcon(theme.icon("more", theme.MUTED, 18))
        more.setIconSize(QSize(18, 18))
        more.setFixedSize(30, 28)
        more.setCursor(Qt.CursorShape.PointingHandCursor)
        more.setToolTip("更多操作")
        more.setEnabled(not busy)
        more.clicked.connect(self._show_menu)
        row2.addWidget(more)
        right.addLayout(row2)
        right.addStretch(1)
        root.addLayout(right)

    @staticmethod
    def _dot() -> QLabel:
        d = QLabel("·")
        d.setObjectName("Muted")
        return d

    def _show_menu(self) -> None:
        menu = QMenu(self)
        act_rename = menu.addAction(theme.icon("edit", theme.TEXT, 16), "重命名")
        menu.addSeparator()
        act_delete = menu.addAction(theme.icon("trash", theme.RED, 16), "删除账号")
        chosen = menu.exec(self.sender().mapToGlobal(QPoint(0, self.sender().height() + 4)))
        if chosen == act_rename:
            self.rename_requested.emit(self.account_id)
        elif chosen == act_delete:
            self.delete_requested.emit(self.account_id)


class EmptyState(QFrame):
    add_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(30, 46, 30, 46)
        lay.setSpacing(10)
        lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        circle = QLabel()
        circle.setFixedSize(72, 72)
        circle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        circle.setStyleSheet(f"background: {theme.ACCENT_SOFT}; border-radius: 36px;")
        circle.setPixmap(theme.pixmap("wechat", "#058A43", 34, 1.6))
        lay.addWidget(circle, 0, Qt.AlignmentFlag.AlignHCenter)
        title = QLabel("还没有保存任何微信账号")
        title.setStyleSheet("font-size: 17px; font-weight: 700;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(title)
        desc = QLabel("添加账号时用手机扫码一次并开启自动登录。之后切换账号、重启电脑，都能一键进入微信。")
        desc.setObjectName("Muted")
        desc.setWordWrap(True)
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        desc.setFixedWidth(520)
        lay.addWidget(desc, 0, Qt.AlignmentFlag.AlignHCenter)
        btn = QPushButton("添加第一个账号")
        btn.setObjectName("Primary")
        btn.setIcon(theme.icon("plus", "#FFFFFF", 16))
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(self.add_requested.emit)
        lay.addSpacing(4)
        lay.addWidget(btn, 0, Qt.AlignmentFlag.AlignHCenter)
