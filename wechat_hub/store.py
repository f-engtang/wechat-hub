"""Account and settings persistence (JSON, atomic writes)."""

from __future__ import annotations

import json
import logging
import os
import time
from typing import Any

from .paths import settings_file

log = logging.getLogger(__name__)

DEFAULT_SETTINGS: dict[str, Any] = {
    "auto_start": False,
    "auto_login_on_boot": True,
    "minimize_to_tray": True,
    "start_minimized": False,
    "last_account_id": "",
    "seen_welcome": False,
}


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


class Store:
    def __init__(self, path: str | os.PathLike | None = None) -> None:
        self.path = str(path or settings_file())
        self.data: dict[str, Any] = {"version": 1, "settings": dict(DEFAULT_SETTINGS), "accounts": []}
        self.load()

    def load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
            if isinstance(raw, dict):
                settings = dict(DEFAULT_SETTINGS)
                settings.update(raw.get("settings") or {})
                accounts = raw.get("accounts") or []
                self.data = {
                    "version": 1,
                    "settings": settings,
                    "accounts": [a for a in accounts if isinstance(a, dict) and a.get("id")],
                }
        except FileNotFoundError:
            pass
        except Exception:
            log.exception("Failed to load store, starting with defaults")
            try:
                os.replace(self.path, self.path + ".broken")
            except OSError:
                pass

    def save(self) -> None:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.data, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    # ---- settings -----------------------------------------------------
    def get(self, key: str, default: Any = None) -> Any:
        return self.data["settings"].get(key, default)

    def set(self, key: str, value: Any) -> None:
        self.data["settings"][key] = value
        self.save()

    def update_settings(self, **kwargs: Any) -> None:
        self.data["settings"].update(kwargs)
        self.save()

    # ---- accounts -----------------------------------------------------
    def accounts(self) -> list[dict[str, Any]]:
        return list(self.data["accounts"])

    def get_account(self, account_id: str) -> dict[str, Any] | None:
        for acc in self.data["accounts"]:
            if acc.get("id") == account_id:
                return acc
        return None

    def upsert_account(self, account: dict[str, Any]) -> dict[str, Any]:
        existing = self.get_account(account["id"])
        if existing is not None:
            existing.update(account)
            result = existing
        else:
            self.data["accounts"].append(account)
            result = account
        self.save()
        return result

    def remove_account(self, account_id: str) -> bool:
        before = len(self.data["accounts"])
        self.data["accounts"] = [a for a in self.data["accounts"] if a.get("id") != account_id]
        if len(self.data["accounts"]) != before:
            if self.get("last_account_id") == account_id:
                self.data["settings"]["last_account_id"] = ""
            self.save()
            return True
        return False

    def last_account(self) -> dict[str, Any] | None:
        last_id = self.get("last_account_id")
        if last_id:
            acc = self.get_account(last_id)
            if acc:
                return acc
        accounts = sorted(self.accounts(), key=lambda a: a.get("last_used_at") or a.get("created_at") or "", reverse=True)
        return accounts[0] if accounts else None
