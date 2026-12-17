import os
import sys

if sys.stdout is None or sys.stderr is None:  # собранная программа без консоли
    from core.log import open_log

    log_file = open_log(os.path.join(os.path.expanduser("~"), "OmniConvert_log.txt"))
    sys.stdout = sys.stdout or log_file
    sys.stderr = sys.stderr or log_file

import threading

from PySide6.QtWidgets import QApplication

from core import tools
from ui.main_window import MainWindow


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--self-test":
        from core import selftest
        sys.exit(selftest.run(sys.argv[2]))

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
