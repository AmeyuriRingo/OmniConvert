"""Круговое меню: какие в нём пункты и какой сектор под курсором."""
import dataclasses
import math

import pytest

from core import catalog, wheel
from core.images import convert_image


def files(tmp_path, *names):
    for name in names:
        (tmp_path / name).write_bytes(b"")
    return [str(tmp_path / name) for name in names]


def targets(paths, remove_bg=False):
    return [choice.target for choice in wheel.choices(paths, remove_bg)]


def test_queue_comes_first_and_formats_come_from_the_catalog(tmp_path):
    paths = files(tmp_path, "a.png")
    assert targets(paths) == [None, *catalog.targets(paths[0])]
    assert wheel.choices(paths)[0].label == "Добавить\nв очередь"


def test_new_catalog_format_appears_in_the_wheel(tmp_path, monkeypatch):
    monkeypatch.setattr(catalog, "OPERATIONS", [
        dataclasses.replace(op, targets=(*op.targets, "TIFF")) if op.run is convert_image else op
        for op in catalog.OPERATIONS])
    assert "TIFF" in targets(files(tmp_path, "a.png"))


def test_only_formats_common_to_all_files_are_offered(tmp_path):
    assert targets(files(tmp_path, "a.png", "b.mp4")) == [None, "GIF"]
    assert targets(files(tmp_path, "a.png", "b.csv")) == [None]


def test_unsupported_files_are_skipped_and_counted(tmp_path):
    paths = files(tmp_path, "a.png", "b.xyz", "c.jpg")
    assert targets(paths) == [None, *catalog.targets("a.png")]
    assert wheel.describe(paths) == "2 из 3 файлов"


def test_nothing_is_offered_for_unsupported_files(tmp_path):
    assert wheel.choices(files(tmp_path, "a.xyz")) == []
    assert wheel.describe(files(tmp_path, "a.xyz")) == "Формат .xyz\nне поддерживается"


def test_folder_goes_to_the_queue_without_being_read(tmp_path, monkeypatch):
    """Обход большой папки во время перетаскивания подвесил бы Проводник."""
    import os

    monkeypatch.setattr(os, "walk", lambda *a: pytest.fail("папку читать нельзя"))
    (tmp_path / "photos").mkdir()
    assert targets([str(tmp_path / "photos"), *files(tmp_path, "a.png")]) == [None]
    assert wheel.describe([str(tmp_path / "photos")]) == "Папка"


@pytest.mark.parametrize("count, text", [(1, "PNG"), (2, "2 файла"), (5, "5 файлов"), (11, "11 файлов"),
                                         (21, "21 файл"), (22, "22 файла")])
def test_files_are_counted_in_russian(tmp_path, count, text):
    assert wheel.describe(files(tmp_path, *(f"{n}.png" for n in range(count)))) == text


def test_background_removal_restricts_formats_like_in_the_window(tmp_path, monkeypatch):
    monkeypatch.setattr(catalog, "is_available", lambda op: True)
    assert targets(files(tmp_path, "a.png"), remove_bg=True) == [None, "PNG", "WEBP", "GIF"]


# ------------------------------------------------------------ сектора


def at(angle, radius):
    """Точка относительно центра: угол по часовой стрелке от верха, ось y вниз, как на экране."""
    return radius * math.sin(math.radians(angle)), -radius * math.cos(math.radians(angle))


@pytest.mark.parametrize("count", [1, 2, 6, 10])
def test_middle_of_every_sector_is_hit(count):
    for number in range(count):
        for radius in (wheel.R_IN, wheel.R_OUT):
            assert wheel.sector(*at(number * 360 / count, radius), count) == number


def test_first_sector_is_at_the_top_and_they_go_clockwise():
    assert [wheel.sector(*point, 4) for point in ((0, -100), (100, 0), (0, 100), (-100, 0))] == [0, 1, 2, 3]


def test_borders_belong_to_the_nearest_sector():
    assert wheel.sector(*at(44, 100), 4) == 0
    assert wheel.sector(*at(46, 100), 4) == 1
    assert wheel.sector(*at(-44, 100), 4) == 0


def test_centre_and_outside_choose_nothing():
    assert wheel.sector(0, 0, 6) is None
    assert wheel.sector(0, -(wheel.R_HUB - 1), 6) is None
    assert wheel.sector(0, -(wheel.R_OUT + 20), 6) is None
    assert wheel.sector(0, -100, 0) is None
