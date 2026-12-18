import os
import sys

if sys.stdout is None or sys.stderr is None:  # собранная программа без консоли
    from core.log import open_log

    log_file = open_log(os.path.join(os.path.expanduser("~"), "OmniConvert_log.txt"))
    sys.stdout = sys.stdout or log_file
    sys.stderr = sys.stderr or log_file

for stream in (sys.stdout, sys.stderr):  # кодировка нерусской Windows не знает наших сообщений
    stream.reconfigure(encoding="utf-8", errors="backslashreplace")

import threading

from PySide6.QtWidgets import QApplication

from core import tools
from ui.main_window import MainWindow


def command(args):
    """Работа без окна или None, если её не просили."""
    if args[:1] == ["--self-test"] and len(args) in (2, 3):
        from core import selftest
        return lambda: selftest.run(args[1], require_background=args[2:] == ["--with-background"])
    if args == ["--install-background"]:
        from core import background
        return background.install_from_command_line
    return None


def run_command(work):
    """Код выхода вместо необработанной ошибки: в собранной программе она открыла бы окно и ждала клика."""
    try:
        return work()
    except Exception as e:  # noqa: BLE001
        print(f"Ошибка: {e!r}", file=sys.stderr)
        return 1


def main():
    work = command(sys.argv[1:])
    if work:
        sys.exit(run_command(work))

    threading.Thread(target=tools.warm_up, daemon=True).start()
    app = QApplication(sys.argv)
    app.setStyle("Fusion")  # остальное оформление в ui/styles.py

    window = MainWindow()
    window.show()
    files = [arg for arg in sys.argv[1:] if os.path.exists(arg)]
    if files:
        window.add_files(files)

    code = app.exec()
    if not window.queue.shut_down():
        # Осталась работа, которую нельзя прервать (например, разбор PDF), а недописанных файлов нет
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(code)
    sys.exit(code)


if __name__ == "__main__":
    main()
