import ctypes
import os
import sys
import threading

if sys.stdout is None or sys.stderr is None:  # собранная программа без консоли
    from core.log import open_log

    log_file = open_log(os.path.join(os.path.expanduser("~"), "OmniConvert_log.txt"))
    sys.stdout = sys.stdout or log_file
    sys.stderr = sys.stderr or log_file

for stream in (sys.stdout, sys.stderr):  # кодировка нерусской Windows не знает наших сообщений
    stream.reconfigure(encoding="utf-8", errors="backslashreplace")

from core import instance


def command(args):
    """Работа без окна или None, если её не просили."""
    if args[:1] == ["--self-test"] and len(args) in (2, 3):
        from core import selftest
        return lambda: selftest.run(args[1], require_background=args[2:] == ["--with-background"])
    if args == ["--install-background"]:
        from core import background
        return background.install_from_command_line
    if args == ["--quit"]:  # так программу закрывает деинсталлятор
        return lambda: 0 if instance.quit_running(instance.default_name()) else 1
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

    files = [os.path.abspath(arg) for arg in sys.argv[1:] if os.path.exists(arg)]
    try:
        server = instance.claim_or_send(instance.default_name(), {"files": files})
    except instance.NotResponding:
        ctypes.windll.user32.MessageBoxW(None, "OmniConvert уже запущен, но не отвечает. Закройте его в "
                                               "диспетчере задач и попробуйте снова.", "OmniConvert", 0x30)
        sys.exit(1)
    if server:  # иначе файлы приняло уже открытое окно
        run_window(files, server)


def run_window(files, server):
    # Qt загружается только здесь: второму запуску он не нужен
    from PySide6.QtWidgets import QApplication

    from core import shell, tools
    from ui.main_window import MainWindow
    from ui.quick_entry import QuickEntry

    threading.Thread(target=tools.warm_up, daemon=True).start()
    app = QApplication(sys.argv)
    app.setStyle("Fusion")  # остальное оформление в ui/styles.py
    app.setQuitOnLastWindowClosed(False)  # когда выходить, решает QuickEntry

    window = MainWindow()
    window.show()
    if files:
        window.add_files(files)
    entry = QuickEntry(window, server)  # noqa: F841 — живёт, пока работает окно
    try:
        shell.refresh_explorer_menu()
    except OSError as e:
        print(f"Пункт меню Проводника не обновлён: {e}", file=sys.stderr)

    code = app.exec()
    if not window.queue.shut_down():
        # Осталась работа, которую нельзя прервать (например, разбор PDF), а недописанных файлов нет
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(code)
    sys.exit(code)


if __name__ == "__main__":
    main()
