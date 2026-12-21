"""Выгрузка текущих ФИО, логинов и паролей в XLSX."""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


def export_users_xlsx(path: str | Path, rows: list[tuple[str, str, str]]) -> Path:
    target = Path(path)
    if target.suffix.lower() != ".xlsx":
        target = target.with_suffix(".xlsx")

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Пароли"

    headers = ("ФИО", "Логин пользователя", "Пароль")
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="1F4E79")

    for column, title in enumerate(headers, start=1):
        cell = sheet.cell(row=1, column=column, value=title)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")

    for row_index, (fio, login, password) in enumerate(rows, start=2):
        sheet.cell(row=row_index, column=1, value=fio)
        sheet.cell(row=row_index, column=2, value=login)
        sheet.cell(row=row_index, column=3, value=password)

    widths = (36, 28, 28)
    for column, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(column)].width = width

    sheet.auto_filter.ref = f"A1:C{max(1, len(rows) + 1)}"
    sheet.freeze_panes = "A2"
    target.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(target)
    return target
