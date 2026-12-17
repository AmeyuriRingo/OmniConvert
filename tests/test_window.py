import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import pymupdf
import pytest
from PIL import Image

import samples


@pytest.fixture
def window(app, tmp_path, out):
    from ui.main_window import MainWindow

    win = MainWindow()
    win.output_dir = str(out)
    win.show()
    yield win
    win.close()
    assert win.queue.shut_down()


@pytest.fixture
def picture(tmp_path):
    Image.new("RGB", (10, 10)).save(tmp_path / "a.png")
    return str(tmp_path / "a.png")


@pytest.fixture
def broken(tmp_path):
    (tmp_path / "broken.png").write_bytes(b"not an image")
    return str(tmp_path / "broken.png")


def rows(window):
    return window.files.rows()


def wait_for(app, condition, seconds=30):
    deadline = time.time() + seconds
    while not condition():
        assert time.time() < deadline, "не дождались"
        app.processEvents()
        time.sleep(0.01)


def run(app, window):
    """Нажимает «Конвертировать», если это возможно, и ждёт окончания."""
    assert window.actions.convert.isVisible() and window.actions.convert.isEnabled()
    window.actions.convert.click()
    wait_for(app, lambda: not window.queue.busy)


def status(window):
    return window.status.label.text()


def test_second_conversion_works_without_restart(app, window, picture, tmp_path, out):
    window.add_files([picture])
    run(app, window)
    Image.new("RGB", (10, 10)).save(tmp_path / "b.png")
    window.add_files([str(tmp_path / "b.png")])
    run(app, window)
    assert sorted(p.name for p in out.iterdir()) == ["a_converted.png", "b_converted.png"]


def test_done_file_can_be_converted_to_another_format(app, window, picture, out):
    window.add_files([picture])
    run(app, window)
    rows(window)[0].combo_format.setCurrentText("BMP")
    run(app, window)
    assert (out / "a_converted.bmp").exists()


def test_adding_a_finished_file_again_does_not_freeze_the_button(app, window, picture):
    window.add_files([picture])
    run(app, window)
    window.add_files([picture])
    if window.actions.convert.isVisible():
        window.actions.convert.click()
        app.processEvents()
    assert window.actions.convert.isEnabled()


def test_error_reason_and_totals_are_shown(app, window, picture, broken):
    window.add_files([picture, broken])
    run(app, window)
    good, bad = rows(window)
    assert good.lbl_status.text() == "Успешно"
    assert not good.lbl_error.isVisible()
    assert bad.lbl_status.text() == "Ошибка"
    assert bad.lbl_error.isVisible() and "повреждён" in bad.lbl_error.text()
    assert status(window) == "Готово: 1, ошибок: 1"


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


def test_zip_contains_every_sheet(app, window, tmp_path, out):
    samples.make_xlsx(tmp_path / "book.xlsx", {"A": [["a"]], "B": [["b"]]})
    window.add_files([str(tmp_path / "book.xlsx")])
    window.actions.zip.setChecked(True)
    run(app, window)
    with zipfile.ZipFile(out / "OmniConvert_Archive.zip") as archive:
        assert sorted(archive.namelist()) == ["book_converted_A.csv", "book_converted_B.csv"]


def test_zip_keeps_files_with_the_same_name(app, window, tmp_path, out):
    for folder in ("x", "y"):
        (tmp_path / folder).mkdir()
        Image.new("RGB", (10, 10)).save(tmp_path / folder / "a.png")
        window.add_files([str(tmp_path / folder / "a.png")])
    window.output_dir = None
    window.actions.zip.setChecked(True)
    run(app, window)
    with zipfile.ZipFile(tmp_path / "x" / "OmniConvert_Archive.zip") as archive:
        assert sorted(archive.namelist()) == ["a_converted (2).png", "a_converted.png"]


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
    assert window.status.open_folder.isVisible() and window.actions.convert.isVisible()
    assert window.width() == width


# ------------------------------------------------------------ отмена и очередь


def test_cancel_stops_work_and_cancelled_rows_can_run_again(app, window, picture, long_video, out):
    window.add_files([str(long_video), picture])
    rows(window)[0].combo_format.setCurrentText("WEBM")
    assert not window.status.cancel.isVisible()
    window.actions.convert.click()
    wait_for(app, lambda: rows(window)[1].lbl_status.text() == "Успешно")
    assert window.status.cancel.isVisible() and not window.actions.convert.isEnabled()
    assert not window.actions.clear.isEnabled() and not window.actions.remove_bg.isEnabled()
    window.status.cancel.click()
    wait_for(app, lambda: not window.queue.busy, 5)
    video = rows(window)[0]
    assert video.lbl_status.text() == "Отменено"
    assert status(window) == "Готово: 1, отменено: 1"
    assert [p.name for p in out.iterdir()] == ["a_converted.png"]
    assert not window.status.cancel.isVisible()
    window.actions.convert.click()
    wait_for(app, lambda: video.lbl_status.text().startswith("Обработка"))
    window.status.cancel.click()
    wait_for(app, lambda: not window.queue.busy, 5)


def test_third_video_waits_its_turn(app, window, tmp_path, long_video):
    for name in "abc":
        os.link(long_video, tmp_path / f"{name}.mp4")
    window.add_files([str(tmp_path / f"{name}.mp4") for name in "abc"])
    for row in rows(window):
        row.combo_format.setCurrentText("WEBM")
    window.actions.convert.click()
    wait_for(app, lambda: sum(r.lbl_status.text().startswith("Обработка") for r in rows(window)) == 2)
    assert [r.lbl_status.text() for r in rows(window)].count("В очереди") == 1
    assert not rows(window)[2].combo_format.isEnabled()
    window.status.cancel.click()
    assert rows(window)[2].lbl_status.text() == "Отменено"  # ожидающая снята сразу
    wait_for(app, lambda: not window.queue.busy, 5)
    assert all(r.lbl_status.text() == "Отменено" for r in rows(window))


CLOSE_DURING_WORK = r"""
import sys, time
_, src, video, out, work = sys.argv
sys.path.insert(0, src)
import main
from PySide6.QtCore import QTimer
from core import catalog
from ui.main_window import MainWindow

if work == "stuck":  # работа, которую нельзя прервать
    for op in catalog.OPERATIONS:
        object.__setattr__(op, "run", lambda job: time.sleep(60))

original = MainWindow.add_files

def add_and_start(self, paths):
    original(self, paths)
    self.output_dir = out
    for row in self.files.rows():
        row.combo_format.setCurrentText("WEBM")
    self.start_conversion()
    QTimer.singleShot(1500, self.close)

MainWindow.add_files = add_and_start
sys.argv = ["OmniConvert", video]
main.main()
"""


@pytest.mark.parametrize("work", ["ffmpeg", "stuck"])
def test_closing_during_work_quits_and_leaves_nothing(tmp_path, out, long_video, work):
    script = tmp_path / "close.py"
    script.write_text(CLOSE_DURING_WORK, encoding="utf-8")
    src = Path(__file__).parents[1] / "src"
    started = time.time()
    subprocess.run([sys.executable, str(script), str(src), str(long_video), str(out), work],
                   env={**os.environ, "QT_QPA_PLATFORM": "offscreen"}, timeout=20, check=True)
    assert time.time() - started < 12
    assert list(out.iterdir()) == []


# ------------------------------------------------------------ каталог в окне


def offered(combo):
    model = combo.model()
    return [combo.itemText(i) for i in range(combo.count()) if combo.itemText(i) and model.item(i).isEnabled()]


def test_new_catalog_format_appears_in_the_window(app, window, picture, monkeypatch):
    import dataclasses

    from core import catalog
    from core.images import convert_image

    monkeypatch.setattr(catalog, "OPERATIONS", [
        dataclasses.replace(op, targets=(*op.targets, "TIFF")) if op.run is convert_image else op
        for op in catalog.OPERATIONS])
    window.add_files([picture])
    assert "TIFF" in offered(rows(window)[0].combo_format)
    assert "TIFF" in offered(window.formats.combo)


def test_unsupported_files_are_not_added_and_the_reason_is_shown(app, window, picture, tmp_path):
    (tmp_path / "notes.xyz").write_text("x")
    window.add_files([picture, str(tmp_path / "notes.xyz")])
    assert len(rows(window)) == 1
    assert "notes.xyz" in status(window) and ".xyz" in status(window)


def test_documents_are_refused_without_pandoc(app, window, tmp_path, monkeypatch):
    import pypandoc

    monkeypatch.setenv("PYPANDOC_PANDOC", "no-such-pandoc.exe")
    pypandoc.clean_pandocpath_cache()
    try:
        (tmp_path / "a.md").write_text("текст", encoding="utf-8")
        window.add_files([str(tmp_path / "a.md")])
    finally:
        pypandoc.clean_pandocpath_cache()
    assert rows(window) == []
    assert "Pandoc" in status(window)


def test_options_are_shown_only_where_they_work(app, window, picture, sample_dir):
    window.add_files([str(sample_dir / "video.mp4"), str(sample_dir / "audio.mp3")])
    assert not window.actions.optimize.isVisible()
    assert not window.actions.remove_bg.isVisible()
    window.add_files([picture])
    assert window.actions.optimize.isVisible() and window.actions.remove_bg.isVisible()
    assert "PNG" in window.actions.optimize.toolTip()
    rows(window)[2].combo_format.setCurrentText("BMP")
    assert not window.actions.optimize.isVisible()


@pytest.fixture
def no_component(monkeypatch, tmp_path):
    """Собранная программа без компонента удаления фона; скачивать есть что."""
    import fake_component
    from core import background, tools

    monkeypatch.setattr(tools, "MODEL_DIR", str(tmp_path / "empty"))
    component = background.Component({"files": fake_component.files(tmp_path / "source")}, tmp_path / "data")
    monkeypatch.setattr(background, "_component", component)
    return component


def answer(monkeypatch, button):
    from PySide6.QtWidgets import QMessageBox

    asked = []
    monkeypatch.setattr(QMessageBox, "question", lambda parent, title, text, *a: asked.append(text) or button)
    return asked


def test_background_removal_is_offered_for_download_without_the_component(app, window, picture, no_component,
                                                                           monkeypatch, sample_dir):
    from PySide6.QtWidgets import QMessageBox

    from core import background

    window.add_files([str(sample_dir / "audio.mp3")])
    assert not window.actions.get_background.isVisible()
    window.add_files([picture])
    assert window.actions.optimize.isVisible() and not window.actions.remove_bg.isVisible()
    assert window.actions.get_background.isVisible()

    asked = answer(monkeypatch, QMessageBox.StandardButton.No)
    window.actions.get_background.click()
    assert background.megabytes(no_component.size) in asked[0] and "SHA-256" in asked[0]
    assert not window.queue.busy and not no_component.is_installed()

    answer(monkeypatch, QMessageBox.StandardButton.Yes)
    window.actions.get_background.click()
    wait_for(app, lambda: not window.queue.busy)
    assert no_component.is_installed()
    assert "установлено" in status(window)
    assert window.actions.remove_bg.isVisible() and not window.actions.get_background.isVisible()


def test_failed_download_is_explained(app, window, picture, no_component, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    no_component.files[0]["sha256"] = "0" * 64
    window.add_files([picture])
    answer(monkeypatch, QMessageBox.StandardButton.Yes)
    window.actions.get_background.click()
    wait_for(app, lambda: not window.queue.busy)
    assert "SHA-256" in status(window)
    assert window.actions.get_background.isVisible() and window.actions.get_background.isEnabled()


def test_removing_background_restricts_formats_and_resets_finished_rows(app, window, picture):
    window.add_files([picture])
    rows(window)[0].combo_format.setCurrentText("JPG")
    run(app, window)
    window.actions.remove_bg.setChecked(True)
    row = rows(window)[0]
    assert offered(row.combo_format) == ["PNG", "WEBP", "GIF"]
    assert row.combo_format.currentText() == "PNG"
    assert row.lbl_status.text() == "Готов"
    window.actions.remove_bg.setChecked(False)
    assert "JPG" in offered(row.combo_format)


# ------------------------------------------------------------ склейка PDF


@pytest.fixture
def pdfs(tmp_path):
    paths = []
    for name in "ab":
        with pymupdf.open() as pdf:
            pdf.new_page().insert_text((72, 72), name)
            pdf.save(tmp_path / f"{name}.pdf")
        paths.append(str(tmp_path / f"{name}.pdf"))
    return paths


def merge(app, window):
    assert window.formats.merge.isVisible() and window.formats.merge.isEnabled()
    window.formats.merge.click()
    wait_for(app, lambda: not window.queue.busy)


def test_merging_runs_in_background_and_keeps_earlier_result(app, window, pdfs, out):
    window.add_files(pdfs)
    merge(app, window)
    merge(app, window)
    assert sorted(p.name for p in out.iterdir()) == ["Merged_Document (2).pdf", "Merged_Document.pdf"]
    with pymupdf.open(out / "Merged_Document (2).pdf") as merged:
        assert [page.get_text().strip() for page in merged] == ["a", "b"]
    assert "Merged_Document (2).pdf" in status(window)


def test_merge_is_offered_only_for_two_or_more_pdfs(app, window, pdfs, tmp_path):
    window.add_files(pdfs[:1])
    assert not window.formats.merge.isVisible()
    (tmp_path / "c.md").write_text("текст", encoding="utf-8")
    window.add_files([str(tmp_path / "c.md"), pdfs[1]])
    window.sidebar.choose("doc")
    assert window.formats.merge.isVisible()


def test_broken_pdf_is_named_in_the_merge_error(app, window, pdfs, out):
    Path(pdfs[1]).write_bytes(b"broken")
    window.add_files(pdfs)
    merge(app, window)
    assert "b.pdf" in status(window)
    assert list(out.iterdir()) == []


# ------------------------------------------------------------ меню «Отправить»


@pytest.fixture
def messages(monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    shown = []
    monkeypatch.setattr(QMessageBox, "information", lambda parent, title, text: shown.append(("ok", text)))
    monkeypatch.setattr(QMessageBox, "critical", lambda parent, title, text: shown.append(("error", text)))
    return shown


def test_send_to_shortcut_is_created_and_checked(app, window, picture, tmp_path, monkeypatch, messages):
    from PySide6.QtCore import QFileInfo

    exe = tmp_path / "OmniConvert.exe"
    exe.write_bytes(b"")
    (tmp_path / "Microsoft" / "Windows" / "SendTo").mkdir(parents=True)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    window.add_files([picture])
    window.sidebar.send_to.click()
    window.sidebar.send_to.click()  # повторное нажатие обновляет ярлык
    link = tmp_path / "Microsoft" / "Windows" / "SendTo" / "OmniConvert.lnk"
    assert Path(QFileInfo(str(link)).symLinkTarget()) == exe
    assert [kind for kind, _ in messages] == ["ok", "ok"]


def test_send_to_reports_a_failed_shortcut(app, window, picture, tmp_path, monkeypatch, messages):
    monkeypatch.setenv("APPDATA", str(tmp_path / "missing"))
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    window.add_files([picture])
    window.sidebar.send_to.click()
    assert [kind for kind, _ in messages] == ["error"]


def test_send_to_explains_that_it_needs_the_built_program(app, window, picture, monkeypatch, messages):
    monkeypatch.delattr(sys, "frozen", raising=False)
    window.add_files([picture])
    window.sidebar.send_to.click()
    assert messages[0][0] == "error" and "OmniConvert.exe" in messages[0][1]
