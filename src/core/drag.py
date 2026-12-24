"""Когда открывать круговое меню: левая кнопка зажата, мышь сдвинулась, нажат Shift.

Условие и порог взяты из DragShift (dragshift/trigger.py), Copyright (c) 2026 DragShift
contributors, лицензия MIT, текст в THIRD-PARTY-NOTICES.md. Отличие: перетаскивание должно
начаться в Проводнике, в File Pilot или на рабочем столе, иначе меню всплывает в играх.

Состояние кнопок опрашивается, а не перехватывается: для этого не нужны права, и зависшая
программа не подвесит мышь всей системы. Но пока активно окно программы, запущенной от имени
администратора, Windows показывает нам все кнопки отпущенными, и меню не откроется.
"""
import ctypes
import math
import os
from ctypes import wintypes
from dataclasses import dataclass
from typing import Callable

OPEN, CLOSE = "open", "close"

DRAG_THRESHOLD = 10     # на сколько пикселей должна сдвинуться мышь с зажатой кнопкой
LEAVE_DISTANCE = 320    # ушли так далеко от центра меню: оно не нужно. В углу экрана до центра 283
NO_FILES_TICKS = 25     # столько шагов мышь движется над меню, а файлов нет: это не перетаскивание
STILL = 6

FILE_MANAGERS = {  # программа: классы её окон с файлами
    "explorer.exe": {"CabinetWClass", "ExploreWClass",  # окна с папками
                     "Progman", "WorkerW"},             # рабочий стол
    "fpilot.exe": {"File Pilot"},
}


@dataclass(frozen=True)
class Input:
    left: bool
    shift: bool
    escape: bool
    position: tuple


@dataclass(frozen=True)
class Menu:
    """Открытое меню. has_files: система подтвердила, что над ним перетаскивают файлы."""
    center: tuple
    has_files: bool


class DragTrigger:
    def __init__(self, starts_in_file_manager: Callable[[], bool]):
        self.enabled = True
        self._starts_in_file_manager = starts_in_file_manager  # спрашивается один раз, когда нажали кнопку
        self._pressed_at = None
        self._allowed = False
        self._fired = False       # на это нажатие Shift уже ответили
        self._opened_at = None
        self._ticks = 0

    def step(self, now, menu=None):
        """Вызывается по таймеру. OPEN, CLOSE или None, если менять нечего."""
        if not now.shift:
            self._fired = False
        if menu:
            return CLOSE if self._should_close(now, menu) else None
        if not now.left or not self.enabled:
            self._pressed_at = None
            return None
        if self._pressed_at is None:
            self._pressed_at = now.position
            self._allowed = self._starts_in_file_manager()
        if (self._allowed and now.shift and not self._fired
                and math.dist(now.position, self._pressed_at) >= DRAG_THRESHOLD):
            self._fired = True
            self._opened_at = now.position
            self._ticks = 0
            return OPEN
        return None

    def _should_close(self, now, menu):
        if not now.left:
            self._pressed_at = None
            return True
        if now.escape or math.dist(now.position, menu.center) > LEAVE_DISTANCE:
            return True
        if not menu.has_files and math.dist(now.position, self._opened_at or menu.center) > STILL:
            self._ticks += 1
        return not menu.has_files and self._ticks > NO_FILES_TICKS


def is_file_manager(window_class, process):
    return window_class in FILE_MANAGERS.get(process.lower(), ())


# ------------------------------------------------------------ Windows

VK_LBUTTON, VK_RBUTTON, VK_SHIFT, VK_ESCAPE = 0x01, 0x02, 0x10, 0x1B
SM_SWAPBUTTON = 23
GA_ROOT = 2
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

_user32 = ctypes.WinDLL("user32")
_user32.GetAsyncKeyState.restype = ctypes.c_short
_user32.WindowFromPoint.argtypes = wintypes.POINT,
_user32.WindowFromPoint.restype = wintypes.HWND
_user32.GetAncestor.argtypes = wintypes.HWND, wintypes.UINT
_user32.GetAncestor.restype = wintypes.HWND
_user32.GetClassNameW.argtypes = wintypes.HWND, wintypes.LPWSTR, ctypes.c_int
_user32.GetWindowThreadProcessId.argtypes = wintypes.HWND, ctypes.POINTER(wintypes.DWORD)
_kernel32 = ctypes.WinDLL("kernel32")
_kernel32.OpenProcess.restype = wintypes.HANDLE
_kernel32.QueryFullProcessImageNameW.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                 ctypes.POINTER(wintypes.DWORD))
_kernel32.CloseHandle.argtypes = wintypes.HANDLE,


def read_input(position):
    """Кнопки сейчас. Левая кнопка та, которой перетаскивают, даже если в Windows их поменяли местами."""
    def down(key):
        return _user32.GetAsyncKeyState(key) < 0

    left = VK_RBUTTON if _user32.GetSystemMetrics(SM_SWAPBUTTON) else VK_LBUTTON
    return Input(down(left), down(VK_SHIFT), down(VK_ESCAPE), position)


def describe_window(window):
    """Класс окна и имя программы, которой оно принадлежит. Пустые строки, если окна нет."""
    name = ctypes.create_unicode_buffer(256)
    _user32.GetClassNameW(window, name, len(name))
    pid = wintypes.DWORD()
    _user32.GetWindowThreadProcessId(window, ctypes.byref(pid))
    process = _kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid) if pid else None
    if not process:
        return name.value, ""
    try:
        path = ctypes.create_unicode_buffer(32768)
        size = wintypes.DWORD(len(path))
        _kernel32.QueryFullProcessImageNameW(process, 0, path, ctypes.byref(size))
        return name.value, os.path.basename(path.value)
    finally:
        _kernel32.CloseHandle(process)


def cursor_is_over_file_manager():
    point = wintypes.POINT()
    _user32.GetCursorPos(ctypes.byref(point))
    return is_file_manager(*describe_window(_user32.GetAncestor(_user32.WindowFromPoint(point), GA_ROOT)))
