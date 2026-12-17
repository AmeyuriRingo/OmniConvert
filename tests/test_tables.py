import openpyxl
import pytest

import samples


def rows(created):
    assert len(created) == 1
    return [list(r) for r in openpyxl.load_workbook(next(iter(created.values()))).active.iter_rows(values_only=True)]


def test_codes_with_leading_zeros_survive_and_numbers_stay_numbers(tmp_path, convert):
    (tmp_path / "a.csv").write_text("code,qty,price\n007,1,1.5\n010,2,2\n", encoding="utf-8")
    ok, message, created = convert(tmp_path / "a.csv", "XLSX")
    assert ok, message
    assert rows(created) == [["code", "qty", "price"], ["007", 1, 1.5], ["010", 2, 2]]


def test_card_length_numbers_are_not_rounded(tmp_path, convert):
    (tmp_path / "a.csv").write_text("id\n12345678901234567890\n", encoding="utf-8")
    _, _, created = convert(tmp_path / "a.csv", "XLSX")
    assert rows(created) == [["id"], ["12345678901234567890"]]


def test_text_starting_with_equals_is_not_a_formula(tmp_path, convert):
    (tmp_path / "a.csv").write_text("a\n=1+1\n", encoding="utf-8")
    _, _, created = convert(tmp_path / "a.csv", "XLSX")
    cell = openpyxl.load_workbook(next(iter(created.values()))).active["A2"]
    assert (cell.value, cell.data_type) == ("=1+1", "s")


@pytest.mark.parametrize("encoding", ["cp1251", "utf-8-sig", "utf-16"])
def test_csv_saved_by_russian_excel_opens(tmp_path, convert, encoding):
    (tmp_path / "a.csv").write_text('имя;сумма\nАнна;"1,5"\n', encoding=encoding)
    ok, message, created = convert(tmp_path / "a.csv", "XLSX")
    assert ok, message
    assert rows(created) == [["имя", "сумма"], ["Анна", "1,5"]]


def test_every_sheet_is_exported(tmp_path, convert):
    samples.make_xlsx(tmp_path / "book.xlsx", {"Январь": [["a"], [1]], "Февраль": [["b"], [2]], "Пустой": []})
    ok, message, created = convert(tmp_path / "book.xlsx", "CSV")
    assert ok, message
    assert {n: p.read_text(encoding="utf-8").split() for n, p in created.items()} == {
        "book_converted_Январь.csv": ["a", "1"],
        "book_converted_Февраль.csv": ["b", "2"],
    }


def test_whole_numbers_next_to_blanks_stay_whole(tmp_path, convert):
    samples.make_xlsx(tmp_path / "book.xlsx", {"S": [["a", "b"], [1, "x"], [None, "y"]]})
    _, _, created = convert(tmp_path / "book.xlsx", "CSV")
    assert created["book_converted.csv"].read_text(encoding="utf-8").split() == ["a,b", "1,x", ",y"]
