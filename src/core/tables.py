"""Таблицы CSV и XLSX."""
import csv
import datetime
import io
import itertools
import re

import openpyxl

from core.text import read_text

# Больше 15 знаков Excel не хранит точно, ведущие нули отбрасывает
NUMBER = re.compile(r"-?(0|[1-9]\d*)(\.\d+)?")


def xlsx_to_csv(job):
    book = openpyxl.load_workbook(job.source, data_only=True)
    job.check()
    sheets = [(sheet.title, sheet_rows(sheet)) for sheet in book.worksheets]
    sheets = [(title, rows) for title, rows in sheets if rows] or sheets[:1]
    for title, rows in sheets:
        suffix = "_converted" if len(sheets) == 1 else "_converted_" + re.sub(r'[<>|"]', "_", title)
        job.save(suffix, lambda out, rows=rows: write_csv(out, rows))


def csv_to_xlsx(job):
    rows = read_csv(job.source)
    width = max(map(len, rows), default=0)
    numeric = [is_number_column([row[i] for row in rows[1:] or rows if i < len(row)]) for i in range(width)]
    book = openpyxl.Workbook()
    for r, row in enumerate(rows, 1):
        job.check()
        for c, value in enumerate(row, 1):
            if value == "":
                continue
            cell = book.active.cell(r, c)
            if numeric[c - 1] and NUMBER.fullmatch(value):
                cell.value = float(value) if "." in value else int(value)
            else:
                cell.value = value
                cell.data_type = "s"  # иначе "=1+1" станет формулой
    job.save("_converted", book.save)


def read_csv(path):
    text = read_text(path)

    def parse(delimiter, limit=None):
        return list(itertools.islice(csv.reader(io.StringIO(text), delimiter=delimiter), limit))

    def columns(delimiter):
        """Сколько столбцов есть в каждой из первых строк при таком разделителе."""
        return min((len(row) for row in parse(delimiter, 20) if row), default=0)

    return parse(max(",;\t|", key=columns))


def is_number_column(values):
    values = [v for v in values if v != ""]
    return bool(values) and all(
        NUMBER.fullmatch(v) and sum(ch.isdigit() for ch in v) <= 15 for v in values)


def sheet_rows(sheet):
    rows = [list(row) for row in sheet.iter_rows(values_only=True)]
    while rows and all(value is None for value in rows[-1]):
        rows.pop()
    return rows


def write_csv(path, rows):
    def plain(value):
        if isinstance(value, datetime.datetime) and value.time() == datetime.time():
            return value.date()
        return value

    with open(path, "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([plain(value) for value in row] for row in rows)
