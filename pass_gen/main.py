"""Окно генерации и хранения паролей."""

from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

# Позволяет запускать main.py и из корня репозитория, и из папки pass_gen.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from export_xlsx import export_users_xlsx
from password_gen import PasswordError, generate_password, parse_length
from storage import PasswordStore, reminder_state


class AddUserDialog(tk.Toplevel):
    def __init__(self, master: tk.Tk) -> None:
        super().__init__(master)
        self.title("Новый пользователь")
        self.resizable(False, False)
        self.result: tuple[str, str] | None = None
        self.transient(master)
        self.grab_set()

        frame = ttk.Frame(self, padding=16)
        frame.grid(row=0, column=0, sticky="nsew")

        ttk.Label(frame, text="ФИО").grid(row=0, column=0, sticky="w")
        self.fio_var = tk.StringVar()
        fio_entry = ttk.Entry(frame, textvariable=self.fio_var, width=42)
        fio_entry.grid(row=1, column=0, pady=(2, 10), sticky="ew")

        ttk.Label(frame, text="Логин пользователя").grid(row=2, column=0, sticky="w")
        self.login_var = tk.StringVar()
        login_entry = ttk.Entry(frame, textvariable=self.login_var, width=42)
        login_entry.grid(row=3, column=0, pady=(2, 12), sticky="ew")

        buttons = ttk.Frame(frame)
        buttons.grid(row=4, column=0, sticky="e")
        ttk.Button(buttons, text="Отмена", command=self.destroy).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(buttons, text="Добавить", command=self._accept).grid(row=0, column=1)

        self.bind("<Return>", lambda _event: self._accept())
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.bind("<Escape>", lambda _event: self.destroy())
        fio_entry.focus_set()
        self.wait_visibility()
        self.geometry(f"+{master.winfo_rootx() + 80}+{master.winfo_rooty() + 80}")

    def _accept(self) -> None:
        self.result = (self.fio_var.get(), self.login_var.get())
        self.destroy()


class PasswordApp(tk.Tk):
    def __init__(self, store: PasswordStore | None = None) -> None:
        super().__init__()
        self.title("Генератор паролей")
        self.geometry("1040x700")
        self.minsize(920, 600)
        self.store = store or PasswordStore()
        self.show_passwords = tk.BooleanVar(value=True)
        self.length_var = tk.StringVar(value=str(self.store.password_length))
        self.reminder_var = tk.StringVar(value=str(self.store.reminder_months))
        self.history_var = tk.StringVar()
        self.generated_var = tk.StringVar()
        self.status_var = tk.StringVar()
        self._build()
        self.refresh()
        self.after(60_000, self._tick_reminder)

    def _build(self) -> None:
        root = ttk.Frame(self, padding=12)
        root.pack(fill="both", expand=True)

        ttk.Label(
            root,
            text="Генерация и хранение паролей",
            font=("Segoe UI", 16, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            root,
            text=(
                "Пароль не короче 6 символов и содержит не менее 6 букв или цифр. "
                "Нужны знаки трёх из четырёх категорий: A–Z, a–z, 0–9, ! @ № # % ? *. "
                "Нельзя брать 3 подряд символа из логина."
            ),
            wraplength=920,
        ).pack(anchor="w", pady=(4, 10))

        controls = ttk.Frame(root)
        controls.pack(fill="x", pady=(0, 8))
        ttk.Label(controls, text="Длина пароля:").pack(side="left")
        length_entry = ttk.Entry(controls, textvariable=self.length_var, width=6)
        length_entry.pack(side="left", padx=(6, 16))
        ttk.Label(controls, text="Напоминать о смене через, мес.:").pack(side="left")
        reminder_entry = ttk.Entry(controls, textvariable=self.reminder_var, width=5)
        reminder_entry.pack(side="left", padx=(6, 6))
        ttk.Button(controls, text="Сохранить срок", command=self.save_reminder).pack(
            side="left", padx=(0, 16)
        )
        ttk.Checkbutton(
            controls,
            text="Показывать пароли",
            variable=self.show_passwords,
            command=self.refresh,
        ).pack(side="left")
        reminder_entry.bind("<Return>", lambda _event: self.save_reminder())

        self.reminder_label = tk.Label(
            root,
            text="",
            anchor="w",
            justify="left",
            padx=10,
            pady=8,
            font=("Segoe UI", 10, "bold"),
        )
        self.reminder_label.pack(fill="x", pady=(0, 8))

        ttk.Label(
            root,
            textvariable=self.generated_var,
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", pady=(0, 8))

        buttons = ttk.Frame(root)
        buttons.pack(fill="x", pady=(0, 8))
        ttk.Button(buttons, text="Добавить пользователя", command=self.add_user).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(buttons, text="Удалить пользователя", command=self.delete_user).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(
            buttons,
            text="Сменить все пароли",
            command=self.rotate_all_passwords,
        ).pack(side="left", padx=(0, 6))
        ttk.Button(
            buttons,
            text="Удалить текущий набор",
            command=self.delete_current_set,
        ).pack(side="left", padx=(0, 6))
        ttk.Button(buttons, text="Выгрузить в XLSX", command=self.export_xlsx).pack(
            side="left", padx=(0, 6)
        )

        nav = ttk.Frame(root)
        nav.pack(fill="x", pady=(0, 8))
        ttk.Button(nav, text="Предыдущий набор", command=self.show_previous).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(nav, text="Следующий набор", command=self.show_next).pack(
            side="left", padx=(0, 12)
        )
        ttk.Label(nav, text="Наборы и даты генерации:").pack(side="left")
        self.history_box = ttk.Combobox(
            nav,
            textvariable=self.history_var,
            state="readonly",
            width=36,
        )
        self.history_box.pack(side="left", padx=(6, 0))
        self.history_box.bind("<<ComboboxSelected>>", self._on_history_selected)

        table_frame = ttk.Frame(root)
        table_frame.pack(fill="both", expand=True)
        columns = ("fio", "login", "password")
        self.tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            selectmode="browse",
        )
        self.tree.heading("fio", text="ФИО")
        self.tree.heading("login", text="Логин пользователя")
        self.tree.heading("password", text="Пароль")
        self.tree.column("fio", width=340, anchor="w")
        self.tree.column("login", width=220, anchor="w")
        self.tree.column("password", width=260, anchor="w")
        scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        ttk.Label(root, textvariable=self.status_var).pack(anchor="w", pady=(8, 0))
        self.bind("<F5>", lambda _event: self.rotate_all_passwords())

    def refresh(self) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)
        passwords = self.store.current_passwords()
        show = self.show_passwords.get()
        for user in self.store.users:
            password = passwords.get(user["id"], "")
            shown = password if show or not password else "•" * len(password)
            self.tree.insert(
                "",
                "end",
                iid=user["id"],
                values=(user["fio"], user["login"], shown),
            )
        self.status_var.set(self._status_text())
        self._refresh_dates_and_reminder()

    def _refresh_dates_and_reminder(self) -> None:
        labels = self.store.history_labels()
        self.history_box["values"] = labels
        if labels and 0 <= self.store.current_index < len(labels):
            self.history_var.set(labels[self.store.current_index])
            created = (self.store.current_set() or {}).get("created_at", "")
            self.generated_var.set(f"Дата генерации текущего набора: {created}")
        else:
            self.history_var.set("")
            self.generated_var.set("Дата генерации текущего набора: набор ещё не создан")

        state = reminder_state(self.store.latest_change_at(), self.store.reminder_months)
        colors = {
            "none": ("#1F2933", "#E5E7EB"),
            "ok": ("#14532D", "#DCFCE7"),
            "soon": ("#7C2D12", "#FEF3C7"),
            "overdue": ("#7F1D1D", "#FECACA"),
        }
        fg, bg = colors.get(state["level"], colors["none"])
        self.reminder_label.configure(text=state["text"], fg=fg, bg=bg)

    def _tick_reminder(self) -> None:
        if self.winfo_exists():
            self._refresh_dates_and_reminder()
            self.after(60_000, self._tick_reminder)

    def _on_history_selected(self, _event: object | None = None) -> None:
        labels = self.store.history_labels()
        chosen = self.history_var.get()
        if chosen not in labels:
            return
        self.store.current_index = labels.index(chosen)
        self.store.save()
        self.refresh()

    def save_reminder(self) -> None:
        try:
            months = self.store.set_reminder_months(self.reminder_var.get())
        except ValueError as exc:
            messagebox.showerror("Срок напоминания", str(exc), parent=self)
            self.reminder_var.set(str(self.store.reminder_months))
            return
        self.reminder_var.set(str(months))
        self._refresh_dates_and_reminder()

    def _status_text(self) -> str:
        total_users = len(self.store.users)
        if not self.store.history:
            return f"Пользователей: {total_users}. Наборов паролей пока нет."
        current = self.store.current_set() or {}
        created = current.get("created_at", "")
        length = current.get("length", self.store.password_length)
        return (
            f"Пользователей: {total_users}. "
            f"Набор {self.store.current_index + 1} из {len(self.store.history)}, "
            f"длина {length}, создан {created}."
        )

    def _selected_user_id(self) -> str | None:
        selection = self.tree.selection()
        if not selection:
            return None
        return selection[0]

    def add_user(self) -> None:
        dialog = AddUserDialog(self)
        self.wait_window(dialog)
        if not dialog.result:
            return
        fio, login = dialog.result
        try:
            length = None
            if self.store.history:
                length = parse_length(self.length_var.get())
            user = self.store.add_user(fio, login)
            if length is not None:
                password = generate_password(user["login"], length)
                self.store.update_current_password(user["id"], password)
        except (ValueError, PasswordError) as exc:
            messagebox.showerror("Не удалось добавить", str(exc), parent=self)
            return
        self.refresh()

    def delete_user(self) -> None:
        user_id = self._selected_user_id()
        if not user_id:
            messagebox.showinfo("Удаление", "Сначала выберите пользователя в таблице.", parent=self)
            return
        user = self.store.find_user(user_id)
        if not user:
            return
        if not messagebox.askyesno(
            "Удаление",
            f"Удалить пользователя {user['fio']} ({user['login']})?",
            parent=self,
        ):
            return
        self.store.delete_user(user_id)
        self.refresh()

    def rotate_all_passwords(self) -> None:
        if not self.store.users:
            messagebox.showinfo("Генерация", "Сначала добавьте пользователей.", parent=self)
            return
        try:
            length = parse_length(self.length_var.get())
        except PasswordError as exc:
            messagebox.showerror("Длина пароля", str(exc), parent=self)
            return

        passwords: dict[str, str] = {}
        try:
            for user in self.store.users:
                passwords[user["id"]] = generate_password(user["login"], length)
        except PasswordError as exc:
            messagebox.showerror("Генерация", str(exc), parent=self)
            return

        self.store.push_password_set(passwords, length)
        self.length_var.set(str(length))
        self.refresh()

    def delete_current_set(self) -> None:
        if not self.store.history:
            messagebox.showinfo("Наборы паролей", "Удалять пока нечего.", parent=self)
            return
        if not messagebox.askyesno(
            "Удаление набора",
            "Удалить текущий набор паролей? После удаления будет показан предыдущий набор.",
            parent=self,
        ):
            return
        self.store.delete_current_set()
        self.refresh()

    def show_previous(self) -> None:
        if not self.store.show_previous_set():
            messagebox.showinfo("История", "Это самый ранний сохранённый набор.", parent=self)
            return
        self.refresh()

    def show_next(self) -> None:
        if not self.store.show_next_set():
            messagebox.showinfo("История", "Это последний сохранённый набор.", parent=self)
            return
        self.refresh()

    def export_xlsx(self) -> None:
        if not self.store.users:
            messagebox.showinfo("Выгрузка", "Список пользователей пуст.", parent=self)
            return
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Выгрузить в XLSX",
            defaultextension=".xlsx",
            filetypes=[("Книга Excel", "*.xlsx")],
            initialfile="passwords.xlsx",
        )
        if not path:
            return
        try:
            saved = export_users_xlsx(path, self.store.rows_for_export())
        except OSError as exc:
            messagebox.showerror("Выгрузка", str(exc), parent=self)
            return
        messagebox.showinfo("Выгрузка", f"Файл сохранён:\n{saved}", parent=self)


def main() -> None:
    app = PasswordApp()
    app.mainloop()


if __name__ == "__main__":
    main()
