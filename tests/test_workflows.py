"""Workflow tests with WeChat UI calls mocked out."""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("WECHAT_HUB_DATA", str(ROOT / ".testdata" / "unit"))

from wechat_hub.store import Store  # noqa: E402
from wechat_hub.wechat import WeChatInstall, WindowInfo  # noqa: E402
from wechat_hub.workflows import HubEngine, HubError  # noqa: E402


class WorkflowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="wch_wf_"))
        os.environ["WECHAT_HUB_DATA"] = str(self.tmp / "hub")
        self.appdata = self.tmp / "appdata"
        self.root = self.tmp / "WeChatRoot"
        xw = self.root / "xwechat_files"
        (self.appdata / "Tencent" / "xwechat" / "login" / "wxid_aaa").mkdir(parents=True)
        (self.appdata / "Tencent" / "xwechat" / "login" / "wxid_aaa" / "key_info.dat").write_bytes(b"a")
        (xw / "all_users" / "login" / "wxid_aaa").mkdir(parents=True)
        (xw / "all_users" / "login" / "wxid_aaa" / "key_info.db").write_bytes(b"db")
        (xw / "all_users" / "config").mkdir(parents=True)
        (xw / "all_users" / "config" / "global_config").write_bytes(b"cfg")
        (xw / "all_users" / "sqlite").mkdir(parents=True)
        (xw / "all_users" / "head_imgs").mkdir(parents=True)
        (xw / "all_users" / "whatsnew.dat").write_bytes(b"x")
        (xw / "wxid_aaa_1a2b").mkdir(parents=True)
        self.install = WeChatInstall(
            exe=str(self.tmp / "Weixin.exe"),
            install_dir=str(self.root / "Weixin"),
            version="4.2.1.9",
            data_root=str(self.root),
            xwechat_files=str(xw),
        )
        Path(self.install.exe).write_bytes(b"")
        self.store = Store(self.tmp / "store.json")
        self.store.upsert_account(
            {
                "id": "wxid_aaa",
                "alias": "测试号",
                "nickname": "阿唐",
                "has_snapshot": True,
                "last_result": "ok",
                "color": "#07C160",
            }
        )
        self.store.set("last_account_id", "wxid_aaa")
        self.engine = HubEngine(self.store)
        self.engine.install = self.install
        from wechat_hub.snapshots import SnapshotManager

        SnapshotManager(self.install, appdata=str(self.appdata)).capture("wxid_aaa", "阿唐")
        self._old_appdata = os.environ.get("APPDATA")
        os.environ["APPDATA"] = str(self.appdata)
        self.patches = [mock.patch("wechat_hub.workflows.detect_wechat", side_effect=lambda: self.install)]
        for p in self.patches:
            p.start()
        self.addCleanup(self._cleanup)

    def _cleanup(self) -> None:
        for p in self.patches:
            p.stop()
        if self._old_appdata is None:
            os.environ.pop("APPDATA", None)
        else:
            os.environ["APPDATA"] = self._old_appdata
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _login_patches(self, login_win: WindowInfo, main_win: WindowInfo | None = None):
        return [
            mock.patch("wechat_hub.wechat.close_all_wechat", return_value=True),
            mock.patch("wechat_hub.wechat.launch_wechat", return_value=True),
            mock.patch("wechat_hub.wechat.wait_for_login_window", return_value=login_win),
            mock.patch("wechat_hub.wechat.wait_for_main_window", return_value=main_win),
            mock.patch("wechat_hub.wechat.login_windows", return_value=[]),
            mock.patch("wechat_hub.wechat.has_account_data", return_value=True),
            mock.patch("wechat_hub.wechat.click_button", return_value=True),
        ]

    @staticmethod
    def _enter(patches):
        import contextlib

        stack = contextlib.ExitStack()
        entered = [stack.enter_context(p) for p in patches]
        return stack, entered

    def test_login_success_clicks_official_button(self) -> None:
        win = WindowInfo(hwnd=1, pid=1, kind="login_auto", nickname="阿唐", has_enter=True, has_switch=True)
        main = WindowInfo(hwnd=2, pid=1, kind="main", title="微信")
        stack, ps = self._enter(self._login_patches(win, main))
        with stack:
            result = self.engine.login_account("wxid_aaa", allow_click=True)
        click = ps[6]
        self.assertEqual(result["status"], "online")
        click.assert_called_once_with(1, "进入微信")
        self.assertEqual(self.store.get_account("wxid_aaa")["last_result"], "ok")
        self.assertEqual(self.store.get_account("wxid_aaa")["last_login_at"] is not None, True)

    def test_login_qr_marks_reauth(self) -> None:
        win = WindowInfo(hwnd=1, pid=1, kind="login_qr", has_qr=True)
        stack, _ps = self._enter(self._login_patches(win, None))
        with stack:
            with self.assertRaises(HubError) as ctx:
                self.engine.login_account("wxid_aaa")
        self.assertEqual(ctx.exception.code, "reauth")
        self.assertEqual(self.store.get_account("wxid_aaa")["last_result"], "reauth")

    def test_login_nickname_mismatch_does_not_click(self) -> None:
        win = WindowInfo(hwnd=1, pid=1, kind="login_auto", nickname="别人", has_enter=True, has_switch=True)
        stack, ps = self._enter(self._login_patches(win, None))
        with stack:
            with self.assertRaises(HubError) as ctx:
                self.engine.login_account("wxid_aaa")
        self.assertEqual(ctx.exception.code, "mismatch")
        ps[6].assert_not_called()
        self.assertEqual(self.store.get_account("wxid_aaa")["last_result"], "mismatch")

    def test_login_click_then_qr_means_reauth(self) -> None:
        win = WindowInfo(hwnd=1, pid=1, kind="login_auto", nickname="阿唐", has_enter=True)
        patches = self._login_patches(win, None)
        qr = [WindowInfo(hwnd=1, pid=1, kind="login_qr", has_qr=True)]
        patches[4] = mock.patch("wechat_hub.wechat.login_windows", return_value=qr)
        stack, _ps = self._enter(patches)
        with stack:
            with self.assertRaises(HubError) as ctx:
                self.engine.login_account("wxid_aaa")
        self.assertEqual(ctx.exception.code, "reauth")


if __name__ == "__main__":
    unittest.main(verbosity=2)
