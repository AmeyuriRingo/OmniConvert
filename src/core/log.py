import datetime
import os

MAX_SIZE = 1_000_000


def open_log(path):
    """Лог дописывается, а не стирается: ошибка прошлого запуска остаётся видна.
    Разросшийся лог переносится в <имя>.old, предыдущий .old при этом пропадает."""
    try:
        if os.path.getsize(path) > MAX_SIZE:
            os.replace(path, path + ".old")
    except OSError:
        pass
    log = open(path, "a", encoding="utf-8", buffering=1)
    log.write(f"\n===== {datetime.datetime.now():%Y-%m-%d %H:%M:%S}, запуск OmniConvert =====\n")
    return log
