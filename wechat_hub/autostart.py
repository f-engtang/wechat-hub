"""Windows startup registration for the current user."""

from __future__ import annotations

import logging
import os
import sys

from .paths import APP_DIR

log = logging.getLogger(__name__)

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "WeChatHub"


def launch_command(autostart: bool = True) -> str:
    if getattr(sys, "frozen", False):
        exe = sys.executable
        cmd = f'"{exe}"'
    else:
        exe = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        if not os.path.isfile(exe):
            exe = sys.executable
        cmd = f'"{exe}" "{os.path.join(str(APP_DIR), "app.py")}"'
    if autostart:
        cmd += " --autostart"
    return cmd


def set_autostart(enabled: bool) -> bool:
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, launch_command(True))
            else:
                try:
                    winreg.DeleteValue(key, VALUE_NAME)
                except FileNotFoundError:
                    pass
        log.info("Auto-start %s", "enabled" if enabled else "disabled")
        return True
    except Exception:
        log.exception("Failed to update auto-start registry value")
        return False


def is_autostart_enabled() -> bool:
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, VALUE_NAME)
        return bool(value)
    except Exception:
        return False
