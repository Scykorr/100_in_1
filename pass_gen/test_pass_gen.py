"""Проверки генерации паролей, истории и выгрузки."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

from export_xlsx import export_users_xlsx
from password_gen import (
    PasswordError,
    contains_username_run,
    count_alnum,
    count_categories,
    generate_password,
    parse_length,
    validate_password,
)
from datetime import datetime, timedelta

from storage import PasswordStore, reminder_state


class PasswordRulesTest(unittest.TestCase):
    def test_length_bounds(self) -> None:
        with self.assertRaises(PasswordError):
            parse_length(5)
        self.assertEqual(parse_length("12"), 12)

    def test_generated_passwords_meet_rules(self) -> None:
        logins = ["ivanov", "petrov.a", "A1", "sidorova", "user_01"]
        for login in logins:
            for length in (6, 8, 12, 16):
                password = generate_password(login, length)
                validate_password(password, login, length)
                self.assertEqual(len(password), length)
                self.assertGreaterEqual(count_alnum(password), 6)
                self.assertGreaterEqual(count_categories(password), 3)
                self.assertFalse(contains_username_run(password, login))

    def test_rejects_username_run(self) -> None:
        with self.assertRaises(PasswordError):
            validate_password("xxIvan99", "ivanov", 8)

    def test_rejects_two_categories(self) -> None:
        with self.assertRaises(PasswordError):
            validate_password("abcdef", "login", 6)


class StoreAndExportTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "data.json"
        self.store = PasswordStore(self.path)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_history_delete_restores_previous_set(self) -> None:
        user = self.store.add_user("Иванов Иван", "ivanov")
        first = {user["id"]: generate_password("ivanov", 10)}
        second = {user["id"]: generate_password("ivanov", 10)}
        self.store.push_password_set(first, 10)
        self.store.push_password_set(second, 10)
        self.assertEqual(self.store.current_passwords()[user["id"]], second[user["id"]])
        self.assertTrue(self.store.delete_current_set())
        self.assertEqual(self.store.current_passwords()[user["id"]], first[user["id"]])
        reloaded = PasswordStore(self.path)
        self.assertEqual(reloaded.current_passwords()[user["id"]], first[user["id"]])

    def test_export_three_columns(self) -> None:
        user = self.store.add_user("Петрова Анна", "petrova")
        password = generate_password("petrova", 9)
        self.store.push_password_set({user["id"]: password}, 9)
        out = Path(self.tmp.name) / "out.xlsx"
        export_users_xlsx(out, self.store.rows_for_export())
        sheet = load_workbook(out).active
        self.assertEqual(
            [sheet.cell(1, 1).value, sheet.cell(1, 2).value, sheet.cell(1, 3).value],
            ["ФИО", "Логин пользователя", "Пароль"],
        )
        self.assertEqual(
            [sheet.cell(2, 1).value, sheet.cell(2, 2).value, sheet.cell(2, 3).value],
            ["Петрова Анна", "petrova", password],
        )

    def test_generation_date_and_reminder_survive_reload(self) -> None:
        user = self.store.add_user("Иванов Иван", "ivanov")
        self.store.push_password_set({user["id"]: generate_password("ivanov", 8)}, 8)
        self.assertEqual(self.store.reminder_months, 6)
        self.assertTrue(self.store.history[0]["created_at"])
        self.store.set_reminder_months(3)
        reloaded = PasswordStore(self.path)
        self.assertEqual(reloaded.reminder_months, 3)
        self.assertEqual(reloaded.history[0]["created_at"], self.store.history[0]["created_at"])
        self.assertIn(self.store.history[0]["created_at"], reloaded.history_labels()[0])

    def test_update_and_delete_user(self) -> None:
        user = self.store.add_user("Иванов Иван", "ivanov")
        self.store.push_password_set({user["id"]: generate_password("ivanov", 8)}, 8)
        updated = self.store.update_user(user["id"], "Иванов Иван Петрович", "ivanov.i")
        self.assertEqual(updated["fio"], "Иванов Иван Петрович")
        self.assertEqual(updated["login"], "ivanov.i")
        reloaded = PasswordStore(self.path)
        self.assertEqual(reloaded.users[0]["login"], "ivanov.i")
        reloaded.delete_user(user["id"])
        self.assertEqual(reloaded.users, [])
        self.assertEqual(reloaded.current_passwords(), {})

    def test_reminder_colors_by_age(self) -> None:
        changed = datetime(2026, 1, 10, 12, 0).astimezone()
        fresh = reminder_state(changed, 6, now=changed + timedelta(days=20))
        soon = reminder_state(changed, 6, now=changed + timedelta(days=160))
        overdue = reminder_state(changed, 6, now=changed + timedelta(days=200))
        self.assertEqual(fresh["level"], "ok")
        self.assertEqual(soon["level"], "soon")
        self.assertEqual(overdue["level"], "overdue")
        self.assertGreater(overdue["days_passed"], 180)


if __name__ == "__main__":
    unittest.main()
