"""Path helpers, constants and logging setup."""

from __future__ import annotations

import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
VENDOR_DIR = APP_DIR / "vendor"
ASSETS_DIR = APP_DIR / "assets"


def app_data_dir() -> Path:
    """Writable directory for settings, encrypted snapshots and logs."""
    override = os.environ.get("WECHAT_HUB_DATA")
    if override:
        base = Path(override)
    else:
        local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        base = Path(local) / "WeChatHub"
    base.mkdir(parents=True, exist_ok=True)
    return base


def profiles_dir() -> Path:
    p = app_data_dir() / "profiles"
    p.mkdir(parents=True, exist_ok=True)
    return p


def backups_dir() -> Path:
    p = app_data_dir() / "backups"
    p.mkdir(parents=True, exist_ok=True)
    return p


def logs_dir() -> Path:
    p = app_data_dir() / "logs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def settings_file() -> Path:
    return app_data_dir() / "store.json"


def setup_logging() -> None:
    root = logging.getLogger()
    if root.handlers:
        return
    root.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S")
    handler = RotatingFileHandler(logs_dir() / "app.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(fmt)
    root.addHandler(handler)
    if os.environ.get("WECHAT_HUB_CONSOLE") == "1":
        console = logging.StreamHandler()
        console.setFormatter(fmt)
        root.addHandler(console)
    # Keep third-party loggers quiet.
    for noisy in ("uiautomation", "comtypes", "PIL"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def resource_path(relative: str) -> Path:
    """Resolve a bundled resource both in source and PyInstaller one-file mode."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        p = Path(base) / relative
        if p.exists():
            return p
    return APP_DIR / relative
