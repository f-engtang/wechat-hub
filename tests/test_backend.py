"""Backend unit tests: snapshot encryption/restore and store."""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("WECHAT_HUB_DATA", str(ROOT / ".testdata" / "unit"))

from wechat_hub.snapshots import MAGIC_ENC, SnapshotError, SnapshotManager  # noqa: E402
from wechat_hub.store import Store  # noqa: E402
from wechat_hub.wechat import WeChatInstall, mask_wxid  # noqa: E402


class SnapshotTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="wch_test_"))
        os.environ["WECHAT_HUB_DATA"] = str(self.tmp / "hubdata")
        self.appdata = self.tmp / "appdata"
        self.data_root = self.tmp / "WeChatRoot"
        xw = self.data_root / "xwechat_files"
        (self.appdata / "Tencent" / "xwechat" / "login" / "wxid_aaa").mkdir(parents=True)
        (self.appdata / "Tencent" / "xwechat" / "login" / "wxid_aaa" / "key_info.dat").write_bytes(b"secret-a")
        (self.appdata / "Tencent" / "xwechat" / "All Users" / "config").mkdir(parents=True)
        (xw / "all_users" / "login" / "wxid_aaa").mkdir(parents=True)
        (xw / "all_users" / "login" / "wxid_aaa" / "key_info.db").write_bytes(b"db-a")
        (xw / "all_users" / "config").mkdir(parents=True)
        (xw / "all_users" / "config" / "global_config").write_bytes(b"cfg-a")
        (xw / "all_users" / "sqlite").mkdir(parents=True)
        (xw / "all_users" / "sqlite" / "lock.ini").write_bytes(b"")
        (xw / "all_users" / "head_imgs").mkdir(parents=True)
        (xw / "all_users" / "head_imgs" / "a.jpg").write_bytes(b"jpg")
        (xw / "all_users" / "whatsnew.dat").write_bytes(b"x")
        # chat data must never be included or touched
        (xw / "wxid_aaa_1a2b" / "message").mkdir(parents=True)
        (xw / "wxid_aaa_1a2b" / "message" / "chat.db").write_bytes(b"chat-data")
        self.install = WeChatInstall(
            exe=str(self.tmp / "Weixin.exe"),
            install_dir=str(self.data_root / "Weixin"),
            version="4.2.1.9",
            data_root=str(self.data_root),
            xwechat_files=str(xw),
        )
        self.snaps = SnapshotManager(self.install, appdata=str(self.appdata))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_roundtrip_is_encrypted_and_restores_only_state(self) -> None:
        size = self.snaps.capture("wxid_aaa", "测试号")
        self.assertGreater(size, 50)
        raw = self.snaps.path_for("wxid_aaa").read_bytes()
        self.assertTrue(raw.startswith(MAGIC_ENC))
        self.assertNotIn(b"secret-a", raw)
        self.assertNotIn(b"chat-data", raw)
        import io
        import zipfile

        from wechat_hub.snapshots import _unprotect

        names = zipfile.ZipFile(io.BytesIO(_unprotect(raw))).namelist()
        self.assertNotIn("payload.zip", names)
        self.assertIn("manifest.json", names)

        # simulate a different live state
        (self.appdata / "Tencent" / "xwechat" / "login" / "wxid_aaa" / "key_info.dat").write_bytes(b"changed")
        (self.data_root / "xwechat_files" / "all_users" / "login" / "wxid_aaa" / "key_info.db").write_bytes(b"changed-db")
        (self.data_root / "xwechat_files" / "all_users" / "whatsnew.dat").unlink()

        manifest = self.snaps.restore("wxid_aaa")
        self.assertEqual(manifest["wxid"], "wxid_aaa")
        self.assertEqual((self.appdata / "Tencent" / "xwechat" / "login" / "wxid_aaa" / "key_info.dat").read_bytes(), b"secret-a")
        self.assertEqual((self.data_root / "xwechat_files" / "all_users" / "login" / "wxid_aaa" / "key_info.db").read_bytes(), b"db-a")
        self.assertEqual((self.data_root / "xwechat_files" / "all_users" / "whatsnew.dat").read_bytes(), b"x")
        # chat data untouched
        self.assertEqual((self.data_root / "xwechat_files" / "wxid_aaa_1a2b" / "message" / "chat.db").read_bytes(), b"chat-data")
        # live backup exists
        backups = list((Path(os.environ["WECHAT_HUB_DATA"]) / "backups").glob("live_*.snap"))
        self.assertTrue(backups)

    def test_missing_snapshot_raises(self) -> None:
        with self.assertRaises(SnapshotError):
            self.snaps.restore("wxid_nope")

    def test_invalid_wxid_rejected(self) -> None:
        with self.assertRaises(SnapshotError):
            self.snaps.path_for("../evil")

    def test_data_root_change_raises(self) -> None:
        self.snaps.capture("wxid_aaa", "测试号")
        moved = WeChatInstall(**{**self.install.__dict__, "data_root": str(self.tmp / "OtherRoot"), "xwechat_files": str(self.tmp / "OtherRoot" / "xwechat_files")})
        with self.assertRaises(SnapshotError):
            SnapshotManager(moved, appdata=str(self.appdata)).restore("wxid_aaa")

    def test_mask(self) -> None:
        self.assertEqual(mask_wxid("wxid_1234567890"), "wxid_123…7890")
        self.assertEqual(mask_wxid("short"), "short")


class StoreTests(unittest.TestCase):
    def test_store_roundtrip(self) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="wch_store_"))
        try:
            path = tmp / "store.json"
            s = Store(path)
            s.set("auto_start", True)
            s.upsert_account({"id": "wxid_a", "alias": "A", "created_at": "2026-01-01T00:00:00"})
            s.upsert_account({"id": "wxid_b", "alias": "B", "created_at": "2026-01-02T00:00:00"})
            s.set("last_account_id", "wxid_a")
            s2 = Store(path)
            self.assertTrue(s2.get("auto_start"))
            self.assertEqual(s2.last_account()["id"], "wxid_a")
            self.assertEqual(len(s2.accounts()), 2)
            s2.remove_account("wxid_a")
            self.assertEqual(s2.get("last_account_id"), "")
            self.assertEqual(s2.last_account()["id"], "wxid_b")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
