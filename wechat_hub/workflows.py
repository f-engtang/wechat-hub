"""High-level account workflows: scan-to-add, one-click login and switching."""

from __future__ import annotations

import logging
import os
import time
from typing import Callable

from . import wechat
from .snapshots import SnapshotError, SnapshotManager
from .store import Store, now_iso
from .wechat import WeChatInstall, detect_wechat

log = logging.getLogger(__name__)

Progress = Callable[[str], None]


class HubError(Exception):
    def __init__(self, message: str, code: str = "generic") -> None:
        super().__init__(message)
        self.code = code


def _noop(_msg: str) -> None:
    pass


def _norm(name: str) -> str:
    return "".join((name or "").split()).casefold()


def _newest_wxid(install: WeChatInstall, candidates: list[str]) -> str:
    def score(wxid: str) -> float:
        best = 0.0
        paths = [os.path.join(os.environ.get("APPDATA", ""), "Tencent", "xwechat", "login", wxid)]
        if install.xwechat_files:
            paths.append(os.path.join(install.xwechat_files, "all_users", "login", wxid))
            for name in os.listdir(install.xwechat_files):
                if name == wxid or name.startswith(wxid + "_"):
                    paths.append(os.path.join(install.xwechat_files, name))
        for base in paths:
            if os.path.isdir(base):
                try:
                    best = max(best, os.path.getmtime(base))
                except OSError:
                    pass
                for root, _dirs, files in os.walk(base):
                    for f in files:
                        try:
                            best = max(best, os.path.getmtime(os.path.join(root, f)))
                        except OSError:
                            pass
        return best

    return max(candidates, key=score) if candidates else ""


class HubEngine:
    def __init__(self, store: Store | None = None) -> None:
        self.store = store or Store()
        self.install: WeChatInstall = detect_wechat()

    def refresh(self) -> WeChatInstall:
        self.install = detect_wechat()
        return self.install

    # ------------------------------------------------------------------
    def login_account(self, account_id: str, progress: Progress | None = None, allow_click: bool = True) -> dict:
        """Restore the account's snapshot, launch WeChat and accept its auto-login offer."""
        progress = progress or _noop
        install = self.refresh()
        if not install.ok:
            raise HubError(install.error or "未检测到微信 4.x")
        account = self.store.get_account(account_id)
        if account is None:
            raise HubError("账号不存在")
        snaps = SnapshotManager(install)
        if not snaps.exists(account_id):
            raise HubError("该账号还没有保存登录态，请先扫码授权", code="reauth")
        if not wechat.has_account_data(install, account_id):
            raise HubError("本机找不到该账号的微信数据目录，请重新扫码授权", code="reauth")

        progress("正在关闭微信…")
        if not wechat.close_all_wechat():
            raise HubError("无法关闭正在运行的微信，请手动退出后重试")

        progress("正在恢复加密的登录态…")
        try:
            snaps.restore(account_id)
        except SnapshotError as exc:
            raise HubError(str(exc)) from exc

        progress("正在启动微信…")
        if not wechat.launch_wechat(install.exe):
            raise HubError("启动微信失败，请检查安装路径")
        win = wechat.wait_for_login_window(30)
        if win is None:
            raise HubError("微信登录窗口没有出现，请稍后重试")

        if win.kind == "login_qr":
            self._mark_result(account_id, "reauth")
            raise HubError("登录态已失效（微信要求重新扫码），请点“重新授权”扫码一次", code="reauth")
        if win.kind != "login_auto" or not win.has_enter:
            raise HubError("微信登录窗口状态异常，请稍后重试")

        expected = account.get("nickname") or ""
        if expected and win.nickname and _norm(expected) != _norm(win.nickname):
            self._mark_result(account_id, "mismatch")
            raise HubError(
                f"登录窗口显示的是「{win.nickname}」，与账号「{account.get('alias') or expected}」不一致。"
                "已停止自动点击，请重新授权该账号。",
                code="mismatch",
            )

        progress("正在点击“进入微信”…")
        if not allow_click:
            return {"status": "ready", "nickname": win.nickname, "account_id": account_id}
        if not wechat.click_button(win.hwnd, "进入微信"):
            raise HubError("没有找到微信的“进入微信”按钮，请重试")

        progress("等待微信主窗口…")
        main = wechat.wait_for_main_window(30)
        if main is None:
            # Maybe the auto-login token was rejected and WeChat switched to QR.
            after = wechat.login_windows()
            if after and after[0].kind == "login_qr":
                self._mark_result(account_id, "reauth")
                raise HubError("登录态已失效（微信要求重新扫码），请点“重新授权”扫码一次", code="reauth")
            raise HubError("点击“进入微信”后没有等到微信主窗口，请重试")

        self._mark_result(account_id, "ok", nickname=win.nickname or expected, touch_login=True)
        log.info("Account %s logged in via auto-login", account_id)
        return {"status": "online", "nickname": win.nickname or expected, "account_id": account_id, "hwnd": main.hwnd}

    # ------------------------------------------------------------------
    def add_or_reauth(
        self,
        progress: Progress | None = None,
        wait_seconds: float = 240.0,
        cancel_check: Callable[[], bool] | None = None,
    ) -> dict:
        """Scan a QR once, snapshot the resulting state, then verify one-click login."""
        progress = progress or _noop
        install = self.refresh()
        if not install.ok:
            raise HubError(install.error or "未检测到微信 4.x")

        progress("正在关闭当前微信…")
        if not wechat.close_all_wechat():
            raise HubError("无法关闭正在运行的微信，请手动退出后重试")
        time.sleep(0.8)

        pre_saved = set(wechat.saved_login_wxids(install))
        progress("正在打开微信登录窗口…")
        if not wechat.launch_wechat(install.exe):
            raise HubError("启动微信失败，请检查安装路径")
        win = wechat.wait_for_login_window(30)
        if win is None:
            raise HubError("微信登录窗口没有出现，请稍后重试")

        if win.kind == "login_auto":
            progress("正在切换到扫码登录…")
            if not wechat.click_button(win.hwnd, "切换账号"):
                raise HubError("无法切换到扫码登录界面，请手动点击“切换账号”")
            time.sleep(2.0)
            win = wechat.wait_for_login_window(12)
            if win is None:
                raise HubError("没有找到扫码登录界面，请重试")
        if win.kind != "login_qr":
            raise HubError("微信没有显示扫码登录界面，请重试")

        progress("请用手机微信扫码并确认登录（二维码有效期约 2 分钟）")
        deadline = time.time() + wait_seconds
        nickname = ""
        login_hwnd = win.hwnd
        main = None
        while time.time() < deadline:
            if cancel_check and cancel_check():
                wechat.close_all_wechat()
                raise HubError("已取消扫码授权", code="cancelled")
            mains = wechat.main_windows()
            if mains:
                main = mains[0]
                break
            # The login window may show the nickname just before entering.
            if login_hwnd:
                info = wechat._inspect(login_hwnd, 0, True)
                if info.nickname:
                    nickname = info.nickname
            if not wechat.get_pids():
                raise HubError("微信已退出，扫码登录已取消")
            time.sleep(0.8)
        if main is None:
            raise HubError("等待扫码超时，请重试")

        progress("扫码成功，正在保存登录态…")
        time.sleep(5.0)  # let WeChat finish persisting its own login cache
        wechat.close_all_wechat()
        time.sleep(0.8)

        install = self.refresh()
        post_saved = set(wechat.saved_login_wxids(install))
        new_saved = post_saved - pre_saved
        if new_saved:
            wxid = _newest_wxid(install, list(new_saved))
        elif post_saved:
            wxid = _newest_wxid(install, list(post_saved))
        else:
            wxid = wechat.active_wxid(install)
        if not wxid:
            raise HubError("登录成功，但无法识别账号标识，请重试")
        if not wechat.has_account_data(install, wxid):
            raise HubError("登录成功，但没有找到该账号的本地数据目录，请重试")

        existing = self.store.get_account(wxid)
        if not nickname and existing:
            nickname = existing.get("nickname") or ""
        # A nickname captured before the main window appears is a bonus, not a
        # requirement: keep it empty if unknown so verification can learn the
        # real nickname from WeChat's auto-login screen instead of rejecting it.
        alias = (existing or {}).get("alias") or nickname or f"微信账号 {len(self.store.accounts()) + 1}"

        snaps = SnapshotManager(install)
        try:
            size = snaps.capture(wxid, nickname=nickname)
        except SnapshotError as exc:
            raise HubError(f"保存登录态失败：{exc}") from exc

        account = {
            "id": wxid,
            "alias": alias,
            "nickname": nickname,
            "has_snapshot": True,
            "snapshot_size": size,
            "last_result": "ok",
            "last_result_at": now_iso(),
            "last_login_at": (existing or {}).get("last_login_at") or now_iso(),
        }
        if existing is None:
            account["created_at"] = now_iso()
            account["color"] = self._pick_color()
        self.store.upsert_account(account)
        self.store.set("last_account_id", wxid)
        log.info("Snapshot captured for %s", wxid)

        progress("正在验证一键登录…")
        try:
            result = self.login_account(wxid, progress)
        except HubError as exc:
            self._mark_result(wxid, "reauth")
            raise HubError(
                f"扫码结果已保存，但一键登录验证没有通过：{exc}。请再试一次“重新授权”。",
                code="reauth",
            ) from exc
        result["account_id"] = wxid
        result["new_account"] = existing is None
        return result

    # ------------------------------------------------------------------
    def multi_open(self, progress: Progress | None = None) -> dict:
        """Open a second official WeChat instance on the QR screen for another account.

        The user scans once for the extra simultaneously-online account; this is
        the official multi-device flow and does not modify saved snapshots.
        """
        progress = progress or _noop
        install = self.refresh()
        if not install.ok:
            raise HubError(install.error or "未检测到微信 4.x")
        progress("正在打开新的微信窗口…")
        if not wechat.launch_wechat(install.exe):
            raise HubError("启动微信失败")
        win = wechat.wait_for_login_window(25)
        if win is None:
            raise HubError("新的微信窗口没有出现")
        if win.kind == "login_auto":
            progress("正在切换到扫码登录…")
            wechat.click_button(win.hwnd, "切换账号")
            time.sleep(1.8)
        progress("已打开扫码窗口：请用手机扫码登录要同时在线的另一个账号")
        return {"status": "qr_ready"}

    # ------------------------------------------------------------------
    def _mark_result(self, account_id: str, result: str, nickname: str = "", touch_login: bool = False) -> None:
        acc = self.store.get_account(account_id)
        if not acc:
            return
        acc["last_result"] = result
        acc["last_result_at"] = now_iso()
        if nickname:
            acc["nickname"] = nickname
        if touch_login:
            acc["last_login_at"] = now_iso()
            acc["last_used_at"] = now_iso()
        acc["has_snapshot"] = SnapshotManager(self.install).exists(account_id)
        self.store.upsert_account(acc)
        if result == "ok":
            self.store.set("last_account_id", account_id)

    def _pick_color(self) -> str:
        palette = ["#07C160", "#2F6FED", "#8B5CF6", "#F59E0B", "#EC4899", "#0EA5E9", "#14B8A6", "#F97316"]
        used = {a.get("color") for a in self.store.accounts()}
        for c in palette:
            if c not in used:
                return c
        return palette[len(self.store.accounts()) % len(palette)]
