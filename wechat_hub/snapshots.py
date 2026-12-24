"""Encrypted snapshots of WeChat's own login state.

A snapshot contains only WeChat's small login/config state folders (the files
the official client itself uses to offer "进入微信" on its login window).  It
never contains chat databases, passwords, or extracted session tokens, and it
never touches per-account chat data folders under xwechat_files.

Snapshots are ZIP archives encrypted with Windows DPAPI (current Windows user),
stored under %LOCALAPPDATA%\\WeChatHub\\profiles.
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import tempfile
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path

import win32crypt

from .paths import backups_dir, profiles_dir
from .wechat import WeChatInstall

log = logging.getLogger(__name__)

MAGIC_ENC = b"WCHS1"
MAGIC_ZIP = b"PK\x03\x04"
WXID_RE = re.compile(r"^wxid_[A-Za-z0-9]+$")


class SnapshotError(Exception):
    pass


@dataclass(frozen=True)
class StatePart:
    key: str
    target: Path
    is_dir: bool


def build_parts(install: WeChatInstall, appdata: str | None = None) -> list[StatePart]:
    appdata = appdata or os.environ.get("APPDATA", "")
    app = Path(appdata) / "Tencent" / "xwechat"
    xw = Path(install.xwechat_files) if install.xwechat_files else Path("")
    all_users = xw / "all_users"
    return [
        StatePart("appdata_login", app / "login", True),
        StatePart("appdata_allusers", app / "All Users", True),
        StatePart("xw_login", all_users / "login", True),
        StatePart("xw_config", all_users / "config", True),
        StatePart("xw_sqlite", all_users / "sqlite", True),
        StatePart("xw_head_imgs", all_users / "head_imgs", True),
        StatePart("xw_whatsnew", all_users / "whatsnew.dat", False),
    ]


def _protect(data: bytes) -> bytes:
    blob = win32crypt.CryptProtectData(data, "WeChat Hub login snapshot", None, None, None, 0)
    return MAGIC_ENC + blob


def _unprotect(raw: bytes) -> bytes:
    if raw.startswith(MAGIC_ENC):
        try:
            _desc, data = win32crypt.CryptUnprotectData(raw[len(MAGIC_ENC):], None, None, None, 0)
            return data
        except Exception as exc:
            raise SnapshotError("无法解密快照：它只能由保存它的 Windows 用户解密") from exc
    if raw.startswith(MAGIC_ZIP):
        raise SnapshotError("快照未加密，已拒绝加载")
    raise SnapshotError("快照格式无法识别")


def _zip_tree(root: Path, dest: Path) -> None:
    dest_resolved = dest.resolve()
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for current, _dirs, files in os.walk(root):
            cur = Path(current)
            rel_dir = cur.relative_to(root).as_posix()
            if rel_dir != ".":
                zf.writestr(rel_dir.rstrip("/") + "/", "")
            for f in files:
                full = cur / f
                if full.resolve() == dest_resolved:
                    continue
                rel = full.relative_to(root).as_posix()
                try:
                    zf.write(full, rel)
                except OSError as exc:
                    raise SnapshotError(f"读取微信状态文件失败：{full}（{exc}）") from exc


def _safe_rmtree(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.exists():
        shutil.rmtree(path)


def _copy_part(src: Path, dst: Path, is_dir: bool) -> None:
    if is_dir:
        shutil.copytree(src, dst, dirs_exist_ok=True)
    else:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def _write_snapshot(dest: Path, parts: list[StatePart], manifest: dict) -> int:
    work = Path(tempfile.mkdtemp(prefix="wch_cap_"))
    try:
        present: list[str] = []
        for part in parts:
            if part.target.exists():
                _copy_part(part.target, work / part.key, part.is_dir)
                present.append(part.key)
        manifest = dict(manifest)
        manifest["parts"] = present
        (work / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp_zip = work / "payload.zip"
        _zip_tree(work, tmp_zip)
        raw = tmp_zip.read_bytes()
        enc = _protect(raw)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp_dest = dest.with_suffix(dest.suffix + ".tmp")
        tmp_dest.write_bytes(enc)
        os.replace(tmp_dest, dest)
        log.info("Snapshot written: %s (%d bytes, parts=%s)", dest.name, len(enc), ",".join(present))
        return len(enc)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _extract_snapshot(src: Path) -> tuple[Path, dict]:
    if not src.is_file():
        raise SnapshotError("快照文件不存在")
    raw = src.read_bytes()
    zip_bytes = _unprotect(raw)
    work = Path(tempfile.mkdtemp(prefix="wch_res_"))
    try:
        zpath = work / "payload.zip"
        zpath.write_bytes(zip_bytes)
        with zipfile.ZipFile(zpath, "r") as zf:
            for name in zf.namelist():
                if name.startswith("/") or ".." in Path(name).parts:
                    raise SnapshotError("快照内容不安全")
            zf.extractall(work / "x")
        manifest_path = work / "x" / "manifest.json"
        if not manifest_path.is_file():
            raise SnapshotError("快照缺少清单")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        return work, manifest
    except Exception:
        shutil.rmtree(work, ignore_errors=True)
        raise


def _prune_backups(keep: int = 3) -> None:
    files = sorted(backups_dir().glob("live_*.snap"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in files[keep:]:
        try:
            old.unlink()
        except OSError:
            pass


class SnapshotManager:
    def __init__(self, install: WeChatInstall, appdata: str | None = None) -> None:
        self.install = install
        self.appdata = appdata or os.environ.get("APPDATA", "")
        self.parts = build_parts(install, self.appdata)

    def path_for(self, wxid: str) -> Path:
        if not WXID_RE.match(wxid):
            raise SnapshotError("账号标识不合法")
        return profiles_dir() / f"{wxid}.snap"

    def exists(self, wxid: str) -> bool:
        try:
            return self.path_for(wxid).is_file()
        except SnapshotError:
            return False

    def size_for(self, wxid: str) -> int:
        try:
            return self.path_for(wxid).stat().st_size
        except OSError:
            return 0

    def remove(self, wxid: str) -> None:
        try:
            p = self.path_for(wxid)
            if p.exists():
                p.unlink()
        except OSError:
            log.exception("Failed to remove snapshot %s", wxid)

    def capture(self, wxid: str, nickname: str = "", extra: dict | None = None) -> int:
        manifest = {
            "format": 1,
            "wxid": wxid,
            "nickname": nickname,
            "captured_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "data_root": self.install.data_root,
            "wechat_version": self.install.version,
        }
        if extra:
            manifest.update(extra)
        return _write_snapshot(self.path_for(wxid), self.parts, manifest)

    def read_manifest(self, wxid: str) -> dict:
        work, manifest = _extract_snapshot(self.path_for(wxid))
        shutil.rmtree(work, ignore_errors=True)
        return manifest

    def backup_live(self) -> Path | None:
        if not any(p.target.exists() for p in self.parts):
            return None
        stamp = time.strftime("%Y%m%d_%H%M%S") + f"_{int(time.time() * 1000) % 1000:03d}"
        dest = backups_dir() / f"live_{stamp}.snap"
        _write_snapshot(
            dest,
            self.parts,
            {
                "format": 1,
                "wxid": "__live__",
                "captured_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "data_root": self.install.data_root,
                "wechat_version": self.install.version,
            },
        )
        _prune_backups(3)
        return dest

    def restore(self, wxid: str) -> dict:
        """Replace WeChat's live login state with the encrypted snapshot."""
        if not self.exists(wxid):
            raise SnapshotError("该账号还没有保存登录态，请先扫码授权")
        manifest = self.read_manifest(wxid)
        snap_data_root = manifest.get("data_root") or ""
        if snap_data_root and os.path.normcase(os.path.normpath(snap_data_root)) != os.path.normcase(
            os.path.normpath(self.install.data_root)
        ):
            raise SnapshotError("微信数据目录已变化，请重新扫码授权该账号")
        backup = self.backup_live()
        try:
            manifest = self._apply_archive(self.path_for(wxid))
            log.info("Snapshot restored for %s", wxid)
            return manifest
        except Exception as exc:
            log.exception("Restore failed, rolling back live state")
            if backup is not None:
                try:
                    self._apply_archive(backup)
                except Exception:
                    log.exception("Rollback failed")
            if isinstance(exc, SnapshotError):
                raise
            raise SnapshotError(f"恢复登录态失败：{exc}") from exc

    def _apply_archive(self, archive: Path) -> dict:
        work, manifest = _extract_snapshot(archive)
        try:
            snap_root = work / "x"
            snap_wxid = manifest.get("wxid")
            snap_data_root = manifest.get("data_root") or ""
            if snap_wxid != "__live__" and snap_data_root:
                if os.path.normcase(os.path.normpath(snap_data_root)) != os.path.normcase(
                    os.path.normpath(self.install.data_root)
                ):
                    raise SnapshotError("微信数据目录已变化，请重新扫码授权该账号")
            present = set(manifest.get("parts") or [])
            for part in self.parts:
                src = snap_root / part.key
                target = part.target
                _safe_rmtree(target)
                if part.key in present and src.exists():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    _copy_part(src, target, part.is_dir)
                elif part.key in present:
                    log.warning("Snapshot part %s missing on disk", part.key)
            return manifest
        finally:
            shutil.rmtree(work, ignore_errors=True)
