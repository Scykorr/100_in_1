"""Хранение пользователей и истории наборов паролей."""

from __future__ import annotations

import json
import sys
import uuid
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any


def app_dir() -> Path:
    """Каталог рядом с программой: исходники или .exe."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def default_data_path() -> Path:
    return app_dir() / "passwords_data.json"


def _now_iso() -> str:
    return datetime.now().astimezone().strftime("%d.%m.%Y %H:%M")


class PasswordStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else default_data_path()
        self.password_length = 12
        self.users: list[dict[str, str]] = []
        self.history: list[dict[str, Any]] = []
        self.current_index = -1
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            return
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        self.password_length = int(raw.get("password_length", 12))
        self.users = list(raw.get("users", []))
        self.history = list(raw.get("history", []))
        self.current_index = int(raw.get("current_index", -1))
        if self.history:
            self.current_index = max(0, min(self.current_index, len(self.history) - 1))
        else:
            self.current_index = -1

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "password_length": self.password_length,
            "users": self.users,
            "history": self.history,
            "current_index": self.current_index,
        }
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        tmp.replace(self.path)

    def current_passwords(self) -> dict[str, str]:
        if self.current_index < 0 or not self.history:
            return {}
        return dict(self.history[self.current_index].get("passwords", {}))

    def current_set(self) -> dict[str, Any] | None:
        if self.current_index < 0 or not self.history:
            return None
        return self.history[self.current_index]

    def add_user(self, fio: str, login: str) -> dict[str, str]:
        fio = fio.strip()
        login = login.strip()
        if not fio:
            raise ValueError("Укажите ФИО.")
        if not login:
            raise ValueError("Укажите логин пользователя.")
        if any(user["login"].casefold() == login.casefold() for user in self.users):
            raise ValueError("Пользователь с таким логином уже есть.")
        user = {"id": uuid.uuid4().hex, "fio": fio, "login": login}
        self.users.append(user)
        self.save()
        return user

    def delete_user(self, user_id: str) -> None:
        before = len(self.users)
        self.users = [user for user in self.users if user["id"] != user_id]
        if len(self.users) == before:
            raise ValueError("Пользователь не найден.")
        for item in self.history:
            item.get("passwords", {}).pop(user_id, None)
        self.save()

    def find_user(self, user_id: str) -> dict[str, str] | None:
        for user in self.users:
            if user["id"] == user_id:
                return user
        return None

    def push_password_set(self, passwords: dict[str, str], length: int) -> None:
        self.password_length = length
        self.history.append(
            {
                "created_at": _now_iso(),
                "length": length,
                "passwords": dict(passwords),
            }
        )
        self.current_index = len(self.history) - 1
        self.save()

    def update_current_password(self, user_id: str, password: str) -> None:
        if self.current_index < 0:
            self.push_password_set({user_id: password}, self.password_length)
            return
        self.history[self.current_index].setdefault("passwords", {})[user_id] = password
        self.save()

    def delete_current_set(self) -> bool:
        """Удаляет отображаемый набор и показывает предыдущий. False, если удалять нечего."""
        if self.current_index < 0 or not self.history:
            return False
        del self.history[self.current_index]
        if not self.history:
            self.current_index = -1
        elif self.current_index > 0:
            self.current_index -= 1
        else:
            self.current_index = 0
        self.save()
        return True

    def show_previous_set(self) -> bool:
        if self.current_index <= 0:
            return False
        self.current_index -= 1
        self.save()
        return True

    def show_next_set(self) -> bool:
        if self.current_index < 0 or self.current_index >= len(self.history) - 1:
            return False
        self.current_index += 1
        self.save()
        return True

    def rows_for_export(self) -> list[tuple[str, str, str]]:
        passwords = self.current_passwords()
        rows = []
        for user in self.users:
            rows.append((user["fio"], user["login"], passwords.get(user["id"], "")))
        return rows

    def snapshot(self) -> dict[str, Any]:
        return deepcopy(
            {
                "password_length": self.password_length,
                "users": self.users,
                "history": self.history,
                "current_index": self.current_index,
            }
        )
