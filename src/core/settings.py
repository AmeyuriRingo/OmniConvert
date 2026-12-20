"""Папка данных программы и настройки, которые переживают перезапуск."""
import json
import os
from pathlib import Path

DEFAULTS = {
    "shift_menu": True,        # круговое меню по Shift при перетаскивании
    "tray_hint_shown": False,  # подсказка, что закрытое окно осталось в трее
}


def folder():
    return Path(os.environ.get("OMNICONVERT_DATA") or os.path.join(
        os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "OmniConvert"))


def _read():
    try:
        stored = json.loads((folder() / "settings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return stored if isinstance(stored, dict) else {}


def load():
    stored = _read()
    return {key: stored[key] if isinstance(stored.get(key), type(default)) else default
            for key, default in DEFAULTS.items()}


def save(**changes):
    path = folder() / "settings.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(_read() | changes, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, path)
