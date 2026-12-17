import time
import zipfile

import pytest
from PIL import Image

import samples


@pytest.fixture
def window(app, tmp_path):
    from ui.main_window import MainWindow

    win = MainWindow()
    win.output_dir = str(tmp_path / "out")
    (tmp_path / "out").mkdir()
    win.show()
    yield win
    win.threadpool.waitForDone()
    win.close()


@pytest.fixture
def picture(tmp_path):
    Image.new("RGB", (10, 10)).save(tmp_path / "a.png")
    return str(tmp_path / "a.png")


@pytest.fixture
def broken(tmp_path):
    (tmp_path / "broken.png").write_bytes(b"not an image")
    return str(tmp_path / "broken.png")


def rows(window):
    return [window.file_list.itemWidget(window.file_list.item(i)) for i in range(window.file_list.count())]


def run(app, window):
    """Нажимает «Конвертировать», если это возможно, и ждёт окончания."""
    assert window.btn_convert.isVisible() and window.btn_convert.isEnabled()
    window.btn_convert.click()
    deadline = time.time() + 30
    while time.time() < deadline:
        app.processEvents()
        if not any("Обработка" in row.lbl_status.text() for row in rows(window)):
            return
        time.sleep(0.01)
    raise AssertionError("конвертация не закончилась")


def test_second_conversion_works_without_restart(app, window, picture, tmp_path):
    window.add_files([picture])
    run(app, window)
    Image.new("RGB", (10, 10)).save(tmp_path / "b.png")
    window.add_files([str(tmp_path / "b.png")])
    run(app, window)
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == ["a_converted.png", "b_converted.png"]


def test_done_file_can_be_converted_to_another_format(app, window, picture, tmp_path):
    window.add_files([picture])
    run(app, window)
    rows(window)[0].combo_format.setCurrentText("BMP")
    run(app, window)
    assert (tmp_path / "out" / "a_converted.bmp").exists()


def test_adding_a_finished_file_again_does_not_freeze_the_button(app, window, picture):
    window.add_files([picture])
    run(app, window)
    window.add_files([picture])
    if window.btn_convert.isVisible():
        window.btn_convert.click()
        app.processEvents()
    assert window.btn_convert.isEnabled()


def test_error_reason_and_totals_are_shown(app, window, picture, broken):
    window.add_files([picture, broken])
    run(app, window)
    good, bad = rows(window)
    assert good.lbl_status.text() == "Успешно"
    assert not good.lbl_error.isVisible()
    assert bad.lbl_status.text() == "Ошибка"
    assert bad.lbl_error.isVisible() and "повреждён" in bad.lbl_error.text()
    assert window.lbl_status_global.text() == "Готово: 1, ошибок: 1"


def test_failed_file_can_be_retried(app, window, broken):
    window.add_files([broken])
    run(app, window)
    Image.new("RGB", (10, 10)).save(broken)
    run(app, window)
    assert rows(window)[0].lbl_status.text() == "Успешно"
    assert not rows(window)[0].lbl_error.isVisible()


def test_dropped_folder_adds_supported_files_from_all_levels(app, window, tmp_path):
    folder = tmp_path / "photos"
    (folder / "deep").mkdir(parents=True)
    Image.new("RGB", (10, 10)).save(folder / "1.png")
    Image.new("RGB", (10, 10)).save(folder / "deep" / "2.JPG")
    (folder / "notes.xyz").write_text("x")
    window.add_files([str(folder)])
    assert sorted(row.lbl_name.toolTip() for row in rows(window)) == ["1.png", "2.JPG"]


def test_zip_contains_every_sheet(app, window, tmp_path):
    samples.make_xlsx(tmp_path / "book.xlsx", {"A": [["a"]], "B": [["b"]]})
    window.add_files([str(tmp_path / "book.xlsx")])
    window.cb_zip.setChecked(True)
    run(app, window)
    with zipfile.ZipFile(tmp_path / "out" / "OmniConvert_Archive.zip") as archive:
        assert sorted(archive.namelist()) == ["book_converted_A.csv", "book_converted_B.csv"]


def test_file_already_in_the_list_is_not_repeated_with_its_folder(app, window, tmp_path):
    folder = tmp_path / "photos"
    folder.mkdir()
    Image.new("RGB", (10, 10)).save(folder / "1.png")
    window.add_files([(folder / "1.png").as_posix()])  # так пути приходят при перетаскивании
    window.add_files([folder.as_posix()])
    assert len(rows(window)) == 1


def test_window_does_not_grow_when_some_files_fail(app, window, picture, broken):
    window.add_files([picture, broken])
    app.processEvents()
    width = window.width()
    run(app, window)
    app.processEvents()
    assert window.btn_open_folder.isVisible() and window.btn_convert.isVisible()
    assert window.width() == width
