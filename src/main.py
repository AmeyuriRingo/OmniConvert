import sys
import os

if sys.stdout is None or sys.stderr is None:
    log_path = os.path.join(os.path.expanduser("~"), "OmniConvert_log.txt")
    log_file = open(log_path, "w", encoding="utf-8")
    if sys.stdout is None: sys.stdout = log_file
    if sys.stderr is None: sys.stderr = log_file

from PySide6.QtWidgets import QApplication
from ui.main_window import MainWindow

def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--self-test":
        from core import selftest
        sys.exit(selftest.run(sys.argv[2]))

    app = QApplication(sys.argv)
    
    # Применяем встроенный стиль Fusion (остальное стилизуется в main_window.py)
    app.setStyle("Fusion")
    
    window = MainWindow()
    window.show()
    
    if len(sys.argv) > 1:
        files_to_add = [arg for arg in sys.argv[1:] if os.path.exists(arg)]
        if files_to_add:
            window.add_files(files_to_add)

    sys.exit(app.exec())

if __name__ == '__main__':
    main()
