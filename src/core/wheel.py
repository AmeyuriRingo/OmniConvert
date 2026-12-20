"""Круговое меню без окна: пункты для перетаскиваемых файлов и геометрия секторов.

Размеры и разбивка на секторы взяты из DragShift (dragshift/radial.py), Copyright (c) 2026
DragShift contributors, лицензия MIT, текст в THIRD-PARTY-NOTICES.md.
"""
import math
import os
from dataclasses import dataclass

from core import catalog

R_HUB = 50      # центр: отпустить файлы здесь значит передумать
R_IN = 60
R_OUT = 158
R_REACH = 170   # сектор ловит курсор и чуть дальше своего края


@dataclass(frozen=True)
class Choice:
    label: str
    target: str | None  # формат результата, None значит «Добавить в очередь»


QUEUE = Choice("Добавить\nв очередь", None)


def choices(paths, remove_bg=False):
    """Пункты меню: очередь и форматы, в которые каталог переводит каждый из файлов.

    Неподдерживаемые файлы не мешают остальным. Папки целиком идут в очередь: обходить их во
    время перетаскивания нельзя, Проводник ждёт ответа."""
    if any(os.path.isdir(path) for path in paths):
        return [QUEUE]
    kinds = list({catalog.extension(path): path for path in paths if not catalog.refusal(path)}.values())
    if not kinds:
        return []
    common = set.intersection(*(set(catalog.targets(path, remove_bg)) for path in kinds))
    return [QUEUE, *(Choice(t, t) for t in catalog.targets(kinds[0], remove_bg) if t in common)]


def describe(paths):
    """Подпись в центре."""
    if any(os.path.isdir(path) for path in paths):
        return "Папка" if len(paths) == 1 else f"Выбрано: {len(paths)}"
    supported = sum(not catalog.refusal(path) for path in paths)
    if len(paths) == 1 and supported:
        return catalog.extension(paths[0])[1:].upper()
    if not supported:
        kinds = {catalog.extension(path) for path in paths}
        return f"Формат {kinds.pop() or '?'}\nне поддерживается" if len(kinds) == 1 else "Форматы\nне поддерживаются"
    if supported < len(paths):
        return f"{supported} из {len(paths)} {plural(len(paths), 'файла', 'файлов', 'файлов')}"
    return f"{supported} {plural(supported, 'файл', 'файла', 'файлов')}"


def plural(number, one, few, many):
    if number % 10 == 1 and number % 100 != 11:
        return one
    return few if number % 10 in (2, 3, 4) and number % 100 not in (12, 13, 14) else many


def sector(dx, dy, count):
    """Номер сектора в точке относительно центра (ось y вниз). Первый сверху, дальше по часовой стрелке."""
    if not count or not R_HUB < math.hypot(dx, dy) <= R_REACH:
        return None
    span = 360 / count
    return int((math.degrees(math.atan2(dx, -dy)) + span / 2) % 360 // span)
