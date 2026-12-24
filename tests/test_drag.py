"""Когда открывать круговое меню: без мыши, на записанных состояниях кнопок."""
import ctypes

import pytest

from core import drag
from core.drag import CLOSE, OPEN, DragTrigger, Input, Menu


class Mouse:
    """Подаёт в DragTrigger состояния и запоминает решения."""

    def __init__(self, from_explorer=True):
        self.asked = 0
        self.from_explorer = from_explorer
        self.trigger = DragTrigger(self.source)
        self.menu = None

    def source(self):
        self.asked += 1
        return self.from_explorer

    def step(self, x=0, y=0, left=True, shift=False, escape=False):
        return self.trigger.step(Input(left, shift, escape, (x, y)), self.menu)


def test_shift_during_a_drag_from_explorer_opens_the_menu():
    mouse = Mouse()
    assert [mouse.step(0), mouse.step(50), mouse.step(60, shift=True)] == [None, None, OPEN]


def test_drag_that_started_elsewhere_never_opens_the_menu():
    """Игра: левая кнопка и Shift зажаты, мышь движется (issue №5 в Sweetch)."""
    mouse = Mouse(from_explorer=False)
    assert [mouse.step(x, shift=True) for x in range(0, 500, 20)] == [None] * 25


def test_source_is_where_the_button_went_down():
    """Файл из Проводника, который сейчас над другой программой, всё равно из Проводника, и наоборот."""
    mouse = Mouse(from_explorer=True)
    mouse.step(0)
    mouse.from_explorer = False
    assert mouse.step(300, shift=True) is OPEN
    assert mouse.asked == 1

    mouse = Mouse(from_explorer=False)
    mouse.step(0)
    mouse.from_explorer = True
    assert mouse.step(300, shift=True) is None


def test_click_without_movement_does_not_open_the_menu():
    mouse = Mouse()
    assert [mouse.step(0, shift=True), mouse.step(3, 3, shift=True)] == [None, None]


def test_movement_without_the_button_does_nothing():
    mouse = Mouse()
    assert [mouse.step(x, left=False, shift=True) for x in (0, 100)] == [None, None]
    assert mouse.asked == 0


def test_disabled_trigger_does_not_even_look_at_windows():
    mouse = Mouse()
    mouse.trigger.enabled = False
    assert [mouse.step(x, shift=True) for x in (0, 100)] == [None, None]
    assert mouse.asked == 0


def test_held_shift_opens_the_menu_once_and_a_new_press_opens_it_again():
    mouse = Mouse()
    assert [mouse.step(x, shift=True) for x in (0, 50, 60)] == [None, OPEN, None]
    mouse.step(70)
    assert mouse.step(80, shift=True) is OPEN


def test_release_and_escape_close_the_menu():
    for change in ({"left": False}, {"escape": True}):
        mouse = Mouse()
        mouse.step(0)
        mouse.step(50, shift=True)
        mouse.menu = Menu(center=(50, 0), has_files=True)
        assert mouse.step(60) is None
        assert mouse.step(60, **change) is CLOSE


def test_moving_far_from_the_menu_closes_it():
    mouse = Mouse()
    mouse.step(0)
    mouse.menu = Menu(center=(0, 0), has_files=True)
    assert mouse.step(drag.LEAVE_DISTANCE - 1) is None
    assert mouse.step(drag.LEAVE_DISTANCE + 1) is CLOSE


def test_menu_without_files_goes_away_when_the_mouse_moves():
    """Выделение рамкой или перенос окна: файлов нет, прозрачное меню не должно висеть."""
    mouse = Mouse()
    mouse.step(0)
    mouse.step(50, shift=True)
    mouse.menu = Menu(center=(50, 0), has_files=False)
    decisions = [mouse.step(50 + i % 20) for i in range(200)]
    assert CLOSE in decisions
    assert decisions.index(CLOSE) < 60


def test_menu_without_files_waits_for_a_mouse_that_stands_still():
    mouse = Mouse()
    mouse.step(0)
    mouse.step(50, shift=True)
    mouse.menu = Menu(center=(50, 0), has_files=False)
    assert [mouse.step(50) for _ in range(200)] == [None] * 200


@pytest.mark.parametrize("window, process, expected", [
    ("CabinetWClass", "explorer.exe", True),
    ("CabinetWClass", "Explorer.EXE", True),
    ("Progman", "explorer.exe", True),
    ("WorkerW", "explorer.exe", True),
    ("Shell_TrayWnd", "explorer.exe", False),
    ("File Pilot", "FPilot.exe", True),
    ("File Pilot", "explorer.exe", False),
    ("CabinetWClass", "FPilot.exe", False),
    ("WorkerW", "game.exe", False),
    ("UnrealWindow", "VALORANT-Win64-Shipping.exe", False),
    ("", "", False),
])
def test_only_file_managers_and_the_desktop_count(window, process, expected):
    assert drag.is_file_manager(window, process) is expected


def test_real_desktop_window_is_recognised():
    shell_window = ctypes.windll.user32.GetShellWindow()
    if not shell_window:
        pytest.skip("на этом компьютере не запущен Проводник")
    assert drag.is_file_manager(*drag.describe_window(shell_window))


def test_missing_window_is_not_a_file_manager():
    assert not drag.is_file_manager(*drag.describe_window(0))
