"""Хранение пользователей и истории наборов паролей."""

from __future__ import annotations

import json
import sys
import uuid
import calendar
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any

DEFAULT_REMINDER_MONTHS = 6
DATE_DISPLAY = "%d.%m.%Y %H:%M"


def app_dir() -> Path:
    """Каталог рядом с программой: исходники или .exe."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def default_data_path() -> Path:
    return app_dir() / "passwords_data.json"


def now_local() -> datetime:
    return datetime.now().astimezone()


def format_datetime(value: datetime) -> str:
    return value.astimezone().strftime(DATE_DISPLAY)


def parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    text = str(value).strip()
    for fmt in (DATE_DISPLAY, "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S"):
        try:
            parsed = datetime.strptime(text, fmt)
            if parsed.tzinfo is None:
                return parsed.astimezone()
            return parsed
        except ValueError:
            continue
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.astimezone()
    return parsed


def add_months(value: datetime, months: int) -> datetime:
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return value.replace(year=year, month=month, day=day)


def parse_reminder_months(value: str | int) -> int:
    try:
        months = int(str(value).strip())
    except (TypeError, ValueError) as exc:
        raise ValueError("Срок напоминания должен быть целым числом месяцев.") from exc
    if months < 1:
        raise ValueError("Срок напоминания должен быть не меньше 1 месяца.")
    if months > 120:
        raise ValueError("Срок напоминания не должен превышать 120 месяцев.")
    return months


def reminder_state(
    last_changed: datetime | None,
    reminder_months: int,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Считает возраст паролей и цвет напоминания."""
    current = now or now_local()
    if last_changed is None:
        return {
            "level": "none",
            "days_passed": None,
            "days_left": None,
            "text": "Пароли ещё не генерировались. После первой генерации здесь появится счётчик.",
        }

    due = add_months(last_changed, reminder_months)
    passed = max(0, (current.date() - last_changed.date()).days)
    left = (due.date() - current.date()).days
    total_days = max(1, (due.date() - last_changed.date()).days)
    ratio = passed / total_days

    if left < 0:
        level = "overdue"
        text = (
            f"Пароли не менялись {passed} дн. Срок смены — {reminder_months} мес. "
            f"Просрочено на {abs(left)} дн. Нужно сменить пароли."
        )
    elif ratio >= 0.75 or left <= 14:
        level = "soon"
        text = (
            f"С последней смены прошло {passed} дн. "
            f"До обязательной смены осталось {left} дн."
        )
    else:
        level = "ok"
        text = (
            f"С последней смены прошло {passed} дн. "
            f"До следующей смены {left} дн. Срок напоминания: {reminder_months} мес."
        )
    return {
        "level": level,
        "days_passed": passed,
        "days_left": left,
        "due_at": format_datetime(due),
        "text": text,
    }


class PasswordStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else default_data_path()
        self.password_length = 12
        self.reminder_months = DEFAULT_REMINDER_MONTHS
        self.users: list[dict[str, str]] = []
        self.history: list[dict[str, Any]] = []
        self.current_index = -1
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            return
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        self.password_length = int(raw.get("password_length", 12))
        try:
            self.reminder_months = parse_reminder_months(
                raw.get("reminder_months", DEFAULT_REMINDER_MONTHS)
            )
        except ValueError:
            self.reminder_months = DEFAULT_REMINDER_MONTHS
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
            "reminder_months": self.reminder_months,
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

    def update_user(self, user_id: str, fio: str, login: str) -> dict[str, str]:
        fio = fio.strip()
        login = login.strip()
        if not fio:
            raise ValueError("Укажите ФИО.")
        if not login:
            raise ValueError("Укажите логин пользователя.")
        user = self.find_user(user_id)
        if user is None:
            raise ValueError("Пользователь не найден.")
        if any(
            other["id"] != user_id and other["login"].casefold() == login.casefold()
            for other in self.users
        ):
            raise ValueError("Пользователь с таким логином уже есть.")
        user["fio"] = fio
        user["login"] = login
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
        created = now_local()
        self.history.append(
            {
                "created_at": format_datetime(created),
                "created_at_iso": created.isoformat(timespec="seconds"),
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

    def set_created_at(self, item: dict[str, Any] | None) -> datetime | None:
        if not item:
            return None
        return parse_datetime(item.get("created_at_iso") or item.get("created_at"))

    def latest_change_at(self) -> datetime | None:
        dates = [self.set_created_at(item) for item in self.history]
        known = [item for item in dates if item is not None]
        if not known:
            return None
        return max(known)

    def set_reminder_months(self, months: str | int) -> int:
        self.reminder_months = parse_reminder_months(months)
        self.save()
        return self.reminder_months

    def history_labels(self) -> list[str]:
        labels = []
        for index, item in enumerate(self.history, start=1):
            created = item.get("created_at") or "дата неизвестна"
            labels.append(f"Набор {index}: {created}")
        return labels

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
                "reminder_months": self.reminder_months,
                "users": self.users,
                "history": self.history,
                "current_index": self.current_index,
            }
        )
