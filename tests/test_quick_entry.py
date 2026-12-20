"""Быстрый вход в окне: трей, второй запуск, круговое меню, переключатели."""
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent

from core import catalog, instance, settings, shell, wheel
from core.drag import CLOSE, OPEN
from core.tasks import Status

SRC = Path(__file__).parents[1] / "src"


def wait_for(app, condition, seconds=30):
    deadline = time.time() + seconds
    while not condition():
        assert time.time() < deadline, "не дождались"
        app.processEvents()
        time.sleep(0.01)


@pytest.fixture(autouse=True)
def own_data(monkeypatch, tmp_path):
    monkeypatch.setenv("OMNICONVERT_DATA", str(tmp_path / "data"))


@pytest.fixture
def window(app, out):
    from ui.main_window import MainWindow

    win = MainWindow()
    win.output_dir = str(out)
    yield win
    win.keep_running = lambda: False
    win.close()
    assert win.queue.shut_down()


@pytest.fixture
def entry(app, window, monkeypatch):
    from ui import quick_entry

    monkeypatch.setattr(quick_entry.QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: True))
    server = instance.claim(f"OmniConvert-test-{uuid.uuid4().hex}")
    quits = []
    result = quick_entry.QuickEntry(window, server, exit_program=lambda: quits.append(True))
    result.quits = quits
    result.name = server._address.rsplit("\\", 1)[1]
    result.notes = []
    monkeypatch.setattr(result.tray, "showMessage", lambda title, text, *a: result.notes.append(text))
    yield result
    result.watcher.stop()
    server.close()


@pytest.fixture
def pictures(tmp_path):
    paths = []
    for name in ("a.png", "b.png"):
        Image.new("RGB", (10, 10)).save(tmp_path / name)
        paths.append(str(tmp_path / name))
    return paths


# ------------------------------------------------------------ второй запуск и трей


def test_second_launch_puts_files_into_the_open_window(app, window, entry, pictures):
    for path in pictures:
        instance.send(entry.name, {"files": [path]})
    wait_for(app, lambda: window.files.count() == 2)
    assert window.isVisible()
    assert all(row.status is None for row in window.files.rows())


def test_second_launch_without_files_shows_the_window(app, window, entry):
    assert not window.isVisible()
    instance.send(entry.name, {"files": []})
    wait_for(app, window.isVisible)


def test_minimised_window_is_restored(app, window, entry):
    window.showMinimized()
    instance.send(entry.name, {"files": []})
    wait_for(app, lambda: not window.isMinimized())


def test_messages_that_came_before_the_window_are_not_lost(app, window, pictures):
    from ui.quick_entry import QuickEntry

    name = f"OmniConvert-test-{uuid.uuid4().hex}"
    server = instance.claim(name)
    instance.send(name, {"files": pictures})
    late = QuickEntry(window, server, exit_program=lambda: None)
    wait_for(app, lambda: window.files.count() == 2)
    late.watcher.stop()
    server.close()


def test_malformed_message_is_ignored(app, window, entry, pictures):
    instance.send(entry.name, {"files": "C:\\a.png"})
    instance.send(entry.name, {"files": [1, None]})
    instance.send(entry.name, {"files": pictures[:1]})
    wait_for(app, lambda: window.files.count() == 1)


def test_closed_window_stays_in_the_tray_and_explains_it_once(app, window, entry):
    window.show()
    window.close()
    assert not window.isVisible() and not entry.quits
    assert len(entry.notes) == 1 and "трее" in entry.notes[0]
    window.show()
    window.close()
    assert len(entry.notes) == 1
    entry.open_window()
    assert window.isVisible()


def test_window_hidden_in_the_tray_keeps_converting(app, window, entry, pictures, out):
    window.show()
    window.add_files(pictures)
    window.actions.convert.click()
    window.close()
    wait_for(app, lambda: not window.queue.busy)
    assert len(list(out.iterdir())) == 2


def test_closing_quits_when_the_shift_menu_is_off(app, window, entry):
    entry.shift_menu.setChecked(False)
    window.show()
    window.close()
    assert entry.quits


def test_closing_quits_without_a_tray(app, window, entry, monkeypatch):
    from ui import quick_entry

    monkeypatch.setattr(quick_entry.QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: False))
    window.show()
    window.close()
    assert entry.quits


def test_tray_exit_stops_work_and_leaves_no_files(app, window, entry, long_video, out):
    window.show()
    window.add_files([str(long_video)])
    window.files.rows()[0].combo_format.setCurrentText("WEBM")
    window.actions.convert.click()
    wait_for(app, lambda: window.files.rows()[0].status is Status.RUNNING)
    entry.quit_action.trigger()
    assert entry.quits and not window.isVisible()
    assert window.queue.shut_down()
    assert list(out.iterdir()) == []


def test_quit_message_from_the_uninstaller(app, window, entry):
    assert instance.send(entry.name, {"quit": True}) == os.getpid()
    wait_for(app, lambda: entry.quits)


def test_after_quitting_a_new_launch_is_independent(app, window, entry):
    entry.quit()
    again = instance.claim(entry.name)
    assert again is not None
    again.close()


def test_end_of_the_windows_session_is_not_blocked_by_the_tray(app, window, entry):
    window.show()
    app.aboutToQuit.emit()
    assert window.close()


# ------------------------------------------------------------ круговое меню


def event(kind, paths, position=QPointF(0, 0)):
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(path) for path in paths])
    point = position.toPoint() if kind is QDragEnterEvent else position
    result = kind(point, Qt.DropAction.CopyAction | Qt.DropAction.MoveAction, mime,
                  Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier)
    result.mime = mime  # событие хранит только указатель
    return result


def drop(menu, paths, label):
    """Перетаскивает файлы на сектор с этой подписью."""
    menu.popup(QPoint(400, 300))
    enter = event(QDragEnterEvent, paths, QPointF(menu.rect().center()))
    menu.dragEnterEvent(enter)
    assert enter.isAccepted()
    number = [choice.label for choice in menu.choices].index(label)
    dropped = event(QDropEvent, paths, menu.sector_center(number))
    menu.dropEvent(dropped)
    return dropped


def test_menu_is_empty_until_files_arrive(app, entry):
    entry.wheel.popup(QPoint(400, 300))
    assert entry.wheel.isVisible() and not entry.wheel.has_files
    image = entry.wheel.grab().toImage()
    assert max(image.pixelColor(x, 200).alpha() for x in range(0, 400, 5)) <= 2


def test_text_drag_is_refused(app, entry):
    entry.wheel.popup(QPoint(400, 300))
    mime = QMimeData()
    mime.setText("текст")
    enter = QDragEnterEvent(QPoint(200, 200), Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton,
                            Qt.KeyboardModifier.NoModifier)
    entry.wheel.dragEnterEvent(enter)
    assert not enter.isAccepted() and not entry.wheel.has_files


def test_format_from_the_menu_converts_at_once_in_the_background(app, window, entry, pictures, out):
    dropped = drop(entry.wheel, pictures, "WEBP")
    assert dropped.dropAction() == Qt.DropAction.CopyAction  # Shift означал бы «переместить»
    assert not entry.wheel.isVisible()
    wait_for(app, lambda: entry.notes)
    assert sorted(p.name for p in out.iterdir()) == ["a_converted.webp", "b_converted.webp"]
    assert entry.notes == ["Готово: 2"]
    assert not window.isVisible()


def test_queue_item_adds_files_without_converting(app, window, entry, pictures, out):
    drop(entry.wheel, pictures, wheel.QUEUE.label)
    wait_for(app, lambda: window.files.count() == 2)
    assert window.isVisible()
    app.processEvents()
    assert not window.queue.busy
    assert all(row.status is None for row in window.files.rows())
    assert list(out.iterdir()) == []


def test_quick_conversion_does_not_touch_the_waiting_queue(app, window, entry, pictures, out):
    window.add_files(pictures[:1])
    drop(entry.wheel, pictures[1:], "BMP")
    wait_for(app, lambda: entry.notes)
    assert [p.name for p in out.iterdir()] == ["b_converted.bmp"]
    assert window.files.row(pictures[0]).status is None


def test_quick_conversion_works_while_another_one_is_running(app, window, entry, pictures, long_video, out):
    window.add_files([str(long_video)])
    window.files.rows()[0].combo_format.setCurrentText("WEBM")
    window.actions.convert.click()
    drop(entry.wheel, pictures[:1], "BMP")
    wait_for(app, lambda: window.files.row(pictures[0]) and window.files.row(pictures[0]).status is Status.DONE)
    assert window.files.row(str(long_video)).status is Status.RUNNING
    window.cancel()
    wait_for(app, lambda: not window.queue.busy)
    assert window.status.label.text() == "Готово: 1, отменено: 1"


def test_same_file_can_be_converted_again_to_the_same_format(app, window, entry, pictures, out):
    for count in (1, 2):
        drop(entry.wheel, pictures[:1], "JPG")
        wait_for(app, lambda: len(entry.notes) == count)
    assert sorted(p.name for p in out.iterdir()) == ["a_converted (2).jpg", "a_converted.jpg"]


def test_failure_is_reported_when_the_window_is_hidden(app, window, entry, tmp_path):
    (tmp_path / "broken.png").write_bytes(b"x")
    drop(entry.wheel, [str(tmp_path / "broken.png")], "JPG")
    wait_for(app, lambda: entry.notes)
    assert entry.notes == ["Готово: 0, ошибок: 1"]


def test_drop_in_the_centre_does_nothing(app, window, entry, pictures):
    entry.wheel.popup(QPoint(400, 300))
    centre = QPointF(entry.wheel.rect().center())
    entry.wheel.dragEnterEvent(event(QDragEnterEvent, pictures, centre))
    dropped = event(QDropEvent, pictures, centre)
    entry.wheel.dropEvent(dropped)
    app.processEvents()
    assert not dropped.isAccepted() and not entry.wheel.isVisible()
    assert window.files.count() == 0


def test_menu_formats_follow_the_remove_background_option(app, window, entry, pictures, monkeypatch):
    monkeypatch.setattr(catalog, "is_available", lambda op: True)
    window.add_files(pictures[:1])
    window.actions.remove_bg.setChecked(True)
    entry.wheel.popup(QPoint(400, 300))
    entry.wheel.dragEnterEvent(event(QDragEnterEvent, pictures[1:]))
    assert [c.target for c in entry.wheel.choices] == [None, "PNG", "WEBP", "GIF"]


def test_menu_stays_on_the_screen(app, entry):
    screen = app.primaryScreen().geometry()
    for corner in (screen.topLeft(), screen.bottomRight()):
        entry.wheel.popup(corner)
        assert screen.contains(entry.wheel.geometry())


def test_watcher_opens_and_closes_the_menu(app, entry, monkeypatch):
    decisions = []
    monkeypatch.setattr(entry.watcher.trigger, "step", lambda now, menu: decisions.pop(0) if decisions else None)
    decisions.append(OPEN)
    entry.watcher.tick()
    assert entry.wheel.isVisible()
    decisions.append(CLOSE)
    entry.watcher.tick()
    wait_for(app, lambda: not entry.wheel.isVisible(), 5)


# ------------------------------------------------------------ переключатели


def test_shift_menu_switch_is_remembered(app, window, entry):
    assert entry.shift_menu.isChecked() and entry.watcher.is_running
    entry.shift_menu.setChecked(False)
    assert not entry.watcher.is_running and settings.load()["shift_menu"] is False
    entry.shift_menu.setChecked(True)
    assert entry.watcher.is_running and settings.load()["shift_menu"] is True


def test_shift_menu_stays_off_after_restart(app, window):
    from ui.quick_entry import QuickEntry

    settings.save(shift_menu=False)
    entry = QuickEntry(window, None, exit_program=lambda: None)
    assert not entry.shift_menu.isChecked() and not entry.watcher.is_running


@pytest.fixture
def explorer(monkeypatch):
    state = {"on": False, "error": None}

    def change(value):
        if state["error"]:
            raise state["error"]
        state["on"] = value

    monkeypatch.setattr(shell, "is_in_explorer_menu", lambda: state["on"])
    monkeypatch.setattr(shell, "add_to_explorer_menu", lambda: change(True))
    monkeypatch.setattr(shell, "remove_from_explorer_menu", lambda: change(False))
    return state


def test_explorer_item_is_switched_in_the_program(app, window, entry, explorer):
    entry.menu.aboutToShow.emit()
    assert not entry.explorer_menu.isChecked()
    entry.explorer_menu.trigger()
    assert explorer["on"]
    entry.explorer_menu.trigger()
    assert not explorer["on"]


def test_explorer_switch_shows_the_real_state(app, window, entry, explorer):
    explorer["on"] = True
    entry.menu.aboutToShow.emit()
    assert entry.explorer_menu.isChecked()


def test_failed_switch_is_explained_and_returns_back(app, window, entry, explorer, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from core.job import ConversionError

    shown = []
    monkeypatch.setattr(QMessageBox, "critical", lambda parent, title, text: shown.append(text))
    explorer["error"] = ConversionError("нельзя")
    entry.explorer_menu.trigger()
    assert "нельзя" in shown[0] and not entry.explorer_menu.isChecked()


def test_switches_are_reachable_from_an_empty_window(app, window, entry):
    window.show()
    assert window.status.quick.isVisible() and window.status.quick.menu() is entry.menu


# ------------------------------------------------------------ программа целиком


PROGRAM = """
import sys
sys.path.insert(0, sys.argv.pop(1))
import main
from ui.main_window import MainWindow
original = MainWindow.add_files
def add_files(self, paths):
    original(self, paths)
    print("files", self.files.count(), flush=True)
MainWindow.add_files = add_files
main.main()
"""


@pytest.fixture
def launch(tmp_path):
    script = tmp_path / "program.py"
    script.write_text(PROGRAM, encoding="utf-8")
    processes = []

    def run(*args):
        processes.append(subprocess.Popen(
            [sys.executable, str(script), str(SRC), *args], stdout=subprocess.PIPE, text=True, cwd=tmp_path,
            env={**os.environ, "QT_QPA_PLATFORM": "offscreen"}))
        return processes[-1]

    yield run
    for process in processes:
        if process.poll() is None:  # упавший тест не оставляет программу; /T нужен, потому что
            # python.exe из venv запускает настоящий интерпретатор отдельным процессом
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)


def files_in_window(process):
    """Сколько файлов в списке после очередного добавления; остальной вывод библиотек пропускает."""
    for line in process.stdout:
        if line.startswith("files "):
            return int(line.split()[1])
    pytest.fail("программа завершилась")


def test_program_receives_files_from_later_launches_and_quits_on_request(launch, pictures):
    first = launch(pictures[0])
    assert files_in_window(first) == 1
    second = launch("b.png")  # относительный путь от папки второго запуска
    assert second.wait(20) == 0
    assert files_in_window(first) == 2
    assert launch("--quit").wait(20) == 0
    assert first.wait(1) == 0  # --quit дождался завершения


def test_quit_without_a_running_program_succeeds(launch):
    assert launch("--quit").wait(20) == 0


def test_self_test_ignores_the_running_program(launch, tmp_path):
    """Режим без окна не передаёт работу запущенной программе и не ждёт её."""
    server = instance.claim(instance.default_name())
    try:
        (tmp_path / "samples").mkdir()
        process = launch("--self-test", str(tmp_path / "samples"))
        process.wait(60)
        assert (tmp_path / "samples" / "self-test").exists()
        assert server.take() == []
    finally:
        server.close()


def test_menu_opened_in_a_corner_of_the_screen_stays_open(app, entry):
    """Меню сдвигается внутрь экрана, и курсор оказывается далеко от его центра."""
    from core.drag import DragTrigger, Input

    corner = app.primaryScreen().geometry().topLeft()
    entry.wheel.popup(corner)
    now = Input(left=True, shift=True, escape=False, position=(corner.x(), corner.y()))
    assert DragTrigger(lambda: True).step(now, entry.wheel.state()) is None
