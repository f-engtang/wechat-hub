"""WeChat for Windows detection, process control and UI automation helpers.

Only the official WeChat client is driven.  The helper reads the login window's
accessibility tree to tell whether WeChat is offering its own "enter WeChat"
(auto-login) button, and clicks official buttons when asked to.  It never reads
or forges session tokens.
"""

from __future__ import annotations

import csv
import io
import logging
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import win32api
import win32con
import win32gui
import win32process

from .paths import VENDOR_DIR

log = logging.getLogger(__name__)

CREATE_NO_WINDOW = 0x08000000
NICK_PREFIX = "当前登录用户"


def _ensure_vendor() -> None:
    vendor = str(VENDOR_DIR)
    if vendor not in sys.path:
        sys.path.insert(0, vendor)


def _uia():
    _ensure_vendor()
    import uiautomation as auto  # type: ignore

    return auto


@dataclass
class WeChatInstall:
    exe: str = ""
    install_dir: str = ""
    version: str = ""
    data_root: str = ""
    xwechat_files: str = ""
    source: str = ""
    error: str = ""
    legacy: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return bool(self.exe and os.path.isfile(self.exe))

    @property
    def has_data(self) -> bool:
        return bool(self.xwechat_files and os.path.isdir(self.xwechat_files))


@dataclass
class WindowInfo:
    hwnd: int
    pid: int
    title: str = ""
    rect: tuple[int, int, int, int] = (0, 0, 0, 0)
    win_class: str = ""
    uia_class: str = ""
    kind: str = "unknown"  # login_auto | login_qr | login_loading | main | unknown
    nickname: str = ""
    has_enter: bool = False
    has_switch: bool = False
    has_qr: bool = False

    @property
    def width(self) -> int:
        return self.rect[2] - self.rect[0]

    @property
    def height(self) -> int:
        return self.rect[3] - self.rect[1]

    @property
    def is_login(self) -> bool:
        return self.kind.startswith("login")

    @property
    def is_main(self) -> bool:
        return self.kind == "main"


# ---------------------------------------------------------------------------
# Installation / data directory detection
# ---------------------------------------------------------------------------
def _file_version(path: str) -> str:
    try:
        info = win32api.GetFileVersionInfo(path, "\\")
        ms = info.get("FileVersionMS", 0)
        ls = info.get("FileVersionLS", 0)
        return f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}.{ls & 0xFFFF}"
    except Exception:
        return ""


def _registry_install_path() -> tuple[str, str]:
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Tencent\Weixin") as key:
            try:
                path, _ = winreg.QueryValueEx(key, "InstallPath")
            except FileNotFoundError:
                path = ""
            try:
                ver, _ = winreg.QueryValueEx(key, "Version")
            except FileNotFoundError:
                ver = 0
        return str(path or ""), str(ver or "")
    except Exception:
        return "", ""


def _read_data_root(appdata: str | None = None) -> str:
    """Read the data root (parent of xwechat_files) from WeChat's own config."""
    appdata = appdata or os.environ.get("APPDATA", "")
    cfg_dir = Path(appdata) / "Tencent" / "xwechat" / "config"
    if not cfg_dir.is_dir():
        return ""
    for ini in cfg_dir.glob("*.ini"):
        try:
            text = ini.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for line in reversed([ln.strip().strip('"') for ln in text.splitlines() if ln.strip()]):
            if re.match(r"^[A-Za-z]:[\\/]", line) or line.startswith("\\\\"):
                p = Path(line)
                if p.name.lower() == "xwechat_files":
                    return str(p.parent)
                return str(p)
    return ""


def _find_exe(install_dir: str) -> str:
    if not install_dir:
        return ""
    for name in ("Weixin.exe", "WeChat.exe"):
        p = Path(install_dir) / name
        if p.is_file():
            return str(p)
    return ""


def _legacy_info() -> dict:
    candidates = [
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Tencent" / "WeChat" / "WeChat.exe",
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Tencent" / "WeChat" / "WeChat.exe",
        Path("D:/WeChat/WeChat.exe"),
    ]
    for p in candidates:
        if p.is_file():
            return {"exe": str(p), "version": _file_version(str(p)) or "3.x"}
    return {}


def detect_wechat(appdata: str | None = None) -> WeChatInstall:
    appdata = appdata or os.environ.get("APPDATA", "")
    candidates: list[tuple[str, str]] = []
    reg_path, _reg_ver = _registry_install_path()
    if reg_path:
        candidates.append((reg_path, "registry"))
    for p, src in (
        (r"D:\WeChat\Weixin", "D:\\WeChat"),
        (os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Tencent", "Weixin"), "ProgramFiles"),
        (os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "Tencent", "Weixin"), "ProgramFiles(x86)"),
        (os.path.join(os.environ.get("LOCALAPPDATA", ""), "Tencent", "Weixin"), "LocalAppData"),
    ):
        candidates.append((p, src))

    install_dir = exe = source = ""
    seen: set[str] = set()
    for cand, src in candidates:
        key = os.path.normcase(os.path.normpath(cand))
        if key in seen:
            continue
        seen.add(key)
        found = _find_exe(cand)
        if found:
            install_dir, exe, source = os.path.dirname(found), found, src
            break

    data_root = _read_data_root(appdata)
    if not data_root and install_dir:
        parent = os.path.dirname(os.path.normpath(install_dir))
        if os.path.isdir(os.path.join(parent, "xwechat_files")):
            data_root = parent
    if not data_root:
        docs = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Documents"
        if (docs / "xwechat_files").is_dir():
            data_root = str(docs)

    xwechat_files = os.path.join(data_root, "xwechat_files") if data_root else ""
    version = _file_version(exe) if exe else ""
    if not version and install_dir:
        m = re.search(r"(\d+\.\d+\.\d+\.\d+)", install_dir)
        version = m.group(1) if m else ""
    err = "" if exe else "未检测到微信 4.x，请确认已安装官方微信 Windows 版"
    return WeChatInstall(
        exe=exe,
        install_dir=install_dir,
        version=version,
        data_root=data_root,
        xwechat_files=xwechat_files,
        source=source,
        error=err,
        legacy=_legacy_info(),
    )


def mask_wxid(wxid: str) -> str:
    if len(wxid) <= 12:
        return wxid
    return f"{wxid[:8]}…{wxid[-4:]}"


def discover_wxids(install: WeChatInstall) -> list[str]:
    """All wxids with local account data or saved login cache."""
    found: set[str] = set()
    if install.xwechat_files and os.path.isdir(install.xwechat_files):
        for name in os.listdir(install.xwechat_files):
            m = re.match(r"^(wxid_[A-Za-z0-9]+?)(?:_[0-9a-fA-F]{4})?$", name)
            if m and os.path.isdir(os.path.join(install.xwechat_files, name)):
                found.add(m.group(1))
    for base in (
        os.path.join(install.xwechat_files, "all_users", "login") if install.xwechat_files else "",
        os.path.join(os.environ.get("APPDATA", ""), "Tencent", "xwechat", "login"),
    ):
        if base and os.path.isdir(base):
            for name in os.listdir(base):
                if name.startswith("wxid_") and os.path.isdir(os.path.join(base, name)):
                    found.add(name)
    return sorted(found)


def saved_login_wxids(install: WeChatInstall) -> list[str]:
    """Wxids for which WeChat currently has a saved-login candidate."""
    base = os.path.join(install.xwechat_files, "all_users", "login") if install.xwechat_files else ""
    if not base or not os.path.isdir(base):
        return []
    return [n for n in os.listdir(base) if n.startswith("wxid_") and os.path.isdir(os.path.join(base, n))]


def has_account_data(install: WeChatInstall, wxid: str) -> bool:
    if not install.xwechat_files or not os.path.isdir(install.xwechat_files):
        return False
    for name in os.listdir(install.xwechat_files):
        if name == wxid or re.match(rf"^{re.escape(wxid)}_[0-9a-fA-F]{{4}}$", name):
            return True
    return False


def active_wxid(install: WeChatInstall) -> str:
    """Best-effort guess of the account WeChat will offer on its login screen."""
    candidates = saved_login_wxids(install)
    if not candidates:
        return ""

    def score(wxid: str) -> float:
        best = 0.0
        for base in (
            os.path.join(install.xwechat_files, "all_users", "login", wxid) if install.xwechat_files else "",
            os.path.join(os.environ.get("APPDATA", ""), "Tencent", "xwechat", "login", wxid),
        ):
            if base and os.path.isdir(base):
                for root, _dirs, files in os.walk(base):
                    for f in files:
                        try:
                            best = max(best, os.path.getmtime(os.path.join(root, f)))
                        except OSError:
                            pass
        if install.xwechat_files:
            try:
                for name in os.listdir(install.xwechat_files):
                    if name == wxid or name.startswith(wxid + "_"):
                        best = max(best, os.path.getmtime(os.path.join(install.xwechat_files, name)))
            except OSError:
                pass
        return best

    return max(candidates, key=score)


# ---------------------------------------------------------------------------
# Process / window helpers
# ---------------------------------------------------------------------------
def get_pids() -> list[int]:
    try:
        out = subprocess.check_output(
            ["tasklist", "/FI", "IMAGENAME eq Weixin.exe", "/FO", "CSV", "/NH"],
            stderr=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW,
        ).decode("gbk", errors="ignore")
    except Exception:
        return []
    pids: list[int] = []
    for row in csv.reader(io.StringIO(out)):
        if len(row) > 1 and row[0].lower() == "weixin.exe":
            try:
                pids.append(int(row[1]))
            except ValueError:
                pass
    return pids


def _window_pids() -> dict[int, int]:
    """Map visible top-level hwnd -> pid for Weixin.exe."""
    pids = set(get_pids())
    if not pids:
        return {}
    result: dict[int, int] = {}

    def cb(hwnd: int, _extra) -> bool:
        try:
            if not win32gui.IsWindowVisible(hwnd):
                return True
            _tid, pid = win32process.GetWindowThreadProcessId(hwnd)
            if pid in pids:
                result[hwnd] = pid
        except Exception:
            pass
        return True

    win32gui.EnumWindows(cb, None)
    return result


def _inspect(hwnd: int, pid: int, use_uia: bool = True) -> WindowInfo:
    try:
        rect = win32gui.GetWindowRect(hwnd)
        title = win32gui.GetWindowText(hwnd)
        win_class = win32gui.GetClassName(hwnd)
    except Exception:
        rect, title, win_class = (0, 0, 0, 0), "", ""
    info = WindowInfo(hwnd=hwnd, pid=pid, title=title, rect=rect, win_class=win_class)
    width, height = info.width, info.height
    if not use_uia:
        info.kind = "unknown"
        return info
    try:
        auto = _uia()
        root = auto.ControlFromHandle(hwnd)
        if root is None:
            return info
        info.uia_class = root.ClassName or ""
        if info.uia_class == "mmui::LoginWindow":
            qr = root.TextControl(searchDepth=20, Name="扫码登录")
            nick = root.TextControl(
                searchDepth=20,
                AutomationId="login_layout_.login_step_layout.auto_login_step_layout.current_login_nick_name",
            )
            enter = root.ButtonControl(searchDepth=20, Name="进入微信")
            switch = root.ButtonControl(searchDepth=20, Name="切换账号")
            info.has_qr = bool(qr.Exists(0.2))
            info.has_enter = bool(enter.Exists(0.2))
            info.has_switch = bool(switch.Exists(0.2))
            if nick.Exists(0.2):
                info.nickname = (nick.Name or "").replace(NICK_PREFIX, "", 1).strip()
            if info.has_qr:
                info.kind = "login_qr"
            elif info.has_enter:
                info.kind = "login_auto"
            else:
                info.kind = "login_loading"
        elif info.uia_class.startswith("mmui::") and "Login" not in info.uia_class:
            info.kind = "main"
        elif width >= 430 and height >= 380 and "微信" in (title or ""):
            info.kind = "main"
        elif width >= 200 and height >= 300 and "微信" in (title or ""):
            # A login window that is still painting.
            info.kind = "login_loading"
    except Exception as exc:
        log.debug("UIA inspect failed for %s: %s", hwnd, exc)
        if width >= 430 and height >= 380 and "微信" in (title or ""):
            info.kind = "main"
    return info


def scan_windows(use_uia: bool = True) -> list[WindowInfo]:
    """Return visible Weixin.exe windows with login/main classification."""
    return [_inspect(h, p, use_uia) for h, p in _window_pids().items()]


def login_windows() -> list[WindowInfo]:
    return [w for w in scan_windows(True) if w.is_login]


def main_windows() -> list[WindowInfo]:
    return [w for w in scan_windows(True) if w.is_main]


def _bring_to_front(hwnd: int) -> None:
    try:
        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        win32gui.SetWindowPos(
            hwnd,
            win32con.HWND_TOPMOST,
            0,
            0,
            0,
            0,
            win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_SHOWWINDOW,
        )
        try:
            win32gui.SetForegroundWindow(hwnd)
        except Exception:
            pass
        time.sleep(0.35)
    except Exception as exc:
        log.debug("bring_to_front failed: %s", exc)


def _release_topmost(hwnd: int) -> None:
    try:
        win32gui.SetWindowPos(
            hwnd,
            win32con.HWND_NOTOPMOST,
            0,
            0,
            0,
            0,
            win32con.SWP_NOMOVE | win32con.SWP_NOSIZE,
        )
    except Exception:
        pass


def click_button(hwnd: int, name: str) -> bool:
    """Physically click an official WeChat button by accessible name."""
    auto = _uia()
    try:
        root = auto.ControlFromHandle(hwnd)
        btn = root.ButtonControl(searchDepth=20, Name=name)
        if not btn.Exists(0.5):
            log.warning("Button %r not found in window %s", name, hwnd)
            return False
        _bring_to_front(hwnd)
        try:
            btn.Click()
        except Exception:
            try:
                btn.GetInvokePattern().Invoke()
            except Exception:
                _release_topmost(hwnd)
                raise
        time.sleep(0.3)
        _release_topmost(hwnd)
        log.info("Clicked official WeChat button %r", name)
        return True
    except Exception:
        log.exception("Failed to click button %r", name)
        _release_topmost(hwnd)
        return False


def bring_to_front(hwnd: int) -> None:
    _bring_to_front(hwnd)
    _release_topmost(hwnd)


def launch_wechat(exe: str) -> bool:
    if not exe or not os.path.isfile(exe):
        log.error("Weixin.exe not found: %s", exe)
        return False
    try:
        subprocess.Popen([exe], cwd=os.path.dirname(exe), close_fds=True)
        log.info("Launched WeChat: %s", exe)
        return True
    except Exception:
        log.exception("Failed to launch WeChat")
        return False


def close_all_wechat(timeout: float = 8.0) -> bool:
    """Close every Weixin.exe instance: polite WM_CLOSE first, then terminate."""
    pids = set(get_pids())
    if not pids:
        return True
    windows = _window_pids()
    for hwnd in windows:
        try:
            win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
        except Exception:
            pass
    deadline = time.time() + min(2.5, timeout)
    while time.time() < deadline:
        if not get_pids():
            log.info("WeChat closed gracefully")
            return True
        time.sleep(0.25)
    for pid in get_pids():
        try:
            handle = win32api.OpenProcess(win32con.PROCESS_TERMINATE, False, pid)
            win32api.TerminateProcess(handle, 1)
            win32api.CloseHandle(handle)
        except Exception as exc:
            log.debug("TerminateProcess %s failed: %s", pid, exc)
    deadline = time.time() + 4.0
    while time.time() < deadline:
        if not get_pids():
            log.info("WeChat closed (terminated remaining instances)")
            return True
        time.sleep(0.2)
    return not get_pids()


def wait_for_login_window(timeout: float = 25.0, poll: float = 0.45) -> WindowInfo | None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        wins = login_windows()
        if wins:
            # Prefer a ready window over a still-painting one.
            for w in wins:
                if w.kind in ("login_auto", "login_qr"):
                    return w
            return wins[0]
        time.sleep(poll)
    return None


def wait_for_main_window(timeout: float = 30.0, poll: float = 0.45) -> WindowInfo | None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        wins = main_windows()
        if wins:
            return wins[0]
        time.sleep(poll)
    return None


def wait_login_nickname(hwnd: int, timeout: float = 6.0) -> str:
    deadline = time.time() + timeout
    while time.time() < deadline:
        info = _inspect(hwnd, 0, True)
        if info.nickname:
            return info.nickname
        time.sleep(0.4)
    return ""
