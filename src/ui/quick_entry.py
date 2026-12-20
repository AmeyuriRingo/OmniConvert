"""Быстрый вход: файлы из второго запуска, трей, круговое меню и их переключатели."""
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from core import settings, shell
from core.job import friendly_error
from ui import styles
from ui.drag_watcher import DragWatcher
from ui.icon import app_icon
from ui.wheel import WheelMenu

TITLE = "OmniConvert"


class QuickEntry(QObject):
    _message_arrived = Signal()  # приходит из потока сервера

    def __init__(self, window, server, exit_program=lambda: QApplication.exit(0)):
        super().__init__()
        self._window = window
        self._server = server
        self._exit_program = exit_program
        self._quitting = False
        window.setWindowIcon(app_icon())
        window.keep_running = self._keeps_running
        window.hidden.connect(self._explain_tray)
        window.closed.connect(self.quit)
        window.finished.connect(self._report)
        QApplication.instance().aboutToQuit.connect(self._on_about_to_quit)

        self.wheel = WheelMenu(window.actions.remove_bg.isChecked)
        self.wheel.chosen.connect(self._on_chosen)
        self.watcher = DragWatcher(self.wheel, self)

        self.shift_menu = QAction("Круговое меню по Shift при перетаскивании", self, checkable=True)
        self.shift_menu.setChecked(settings.load()["shift_menu"])
        self.shift_menu.toggled.connect(self._on_shift_menu)
        self.explorer_menu = QAction("Пункт OmniConvert в меню Проводника", self, checkable=True)
        self.explorer_menu.triggered.connect(self._on_explorer_menu)
        self.open_action = QAction("Открыть OmniConvert", self)
        self.open_action.triggered.connect(self.open_window)
        self.quit_action = QAction("Выйти", self)
        self.quit_action.triggered.connect(self.quit)

        self.menu = self._create_menu([self.shift_menu, self.explorer_menu])
        window.status.quick.setMenu(self.menu)
        self.tray = QSystemTrayIcon(app_icon(), self)
        self.tray.setToolTip(TITLE)
        self._tray_menu = self._create_menu([self.open_action, None, self.shift_menu, self.explorer_menu, None,
                                             self.quit_action])
        self.tray.setContextMenu(self._tray_menu)
        self.tray.activated.connect(self._on_tray_click)
        self.tray.messageClicked.connect(self.open_window)
        self.tray.show()

        if self.shift_menu.isChecked():
            self.watcher.start()
        if server:
            self._message_arrived.connect(self._read_messages)
            server.on_message = self._message_arrived.emit
            self._read_messages()  # пришедшие, пока окно открывалось

    def _create_menu(self, actions):
        menu = QMenu()
        menu.setStyleSheet(styles.MENU)
        for action in actions:
            menu.addAction(action) if action else menu.addSeparator()
        menu.aboutToShow.connect(self._update_explorer_menu)
        return menu

    # ------------------------------------------------------------ окно и выход

    def open_window(self):
        self._window.bring_forward()

    def _on_tray_click(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.open_window()

    def _keeps_running(self):
        """Закрытое окно уходит в трей: без запущенной программы меню по Shift не откроется."""
        return self.shift_menu.isChecked() and not self._quitting and QSystemTrayIcon.isSystemTrayAvailable()

    def _explain_tray(self):
        if not settings.load()["tray_hint_shown"]:
            self.tray.showMessage(TITLE, "Программа осталась в трее, чтобы работало меню по Shift. "
                                         "Выйти: правая кнопка на значке.")
            self._save(tray_hint_shown=True)

    def _on_about_to_quit(self):
        self._quitting = True  # например, Windows завершает сеанс

    def quit(self):
        """Окно исчезает сразу, начатую работу останавливает и дожидается main()."""
        if self._quitting:
            return
        self._quitting = True
        if self._server:
            self._server.close()  # с этой секунды новый запуск станет самостоятельной программой
        self.watcher.stop()
        self.tray.hide()
        self._window.close()
        self._exit_program()

    def _read_messages(self):
        for message in self._server.take():
            if message.get("quit"):
                self.quit()
                return
            files = message.get("files")
            if isinstance(files, list):
                files = [path for path in files if isinstance(path, str)]
                if files:
                    self._window.add_files(files)
                self.open_window()

    # ------------------------------------------------------------ круговое меню

    def _on_chosen(self, choice, paths):
        if choice.target:
            self._window.convert_files(paths, choice.target)
            return
        self._window.add_files(paths)
        if self._window.isVisible():
            QApplication.alert(self._window)  # не закрывает Проводник: файлы могут добавлять дальше
        else:
            self.open_window()

    def _report(self, summary):
        if not self._window.isActiveWindow():
            self.tray.showMessage(TITLE, summary)

    # ------------------------------------------------------------ переключатели

    def _on_shift_menu(self, enabled):
        self.watcher.start() if enabled else self.watcher.stop()
        self._save(shift_menu=enabled)

    def _save(self, **changes):
        try:
            settings.save(**changes)
        except OSError as e:
            print(f"Настройки не сохранены: {e}")

    def _on_explorer_menu(self, enabled):
        try:
            shell.add_to_explorer_menu() if enabled else shell.remove_from_explorer_menu()
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self._window, "Ошибка", f"Не удалось изменить меню Проводника:\n{friendly_error(e)}")
        self._update_explorer_menu()

    def _update_explorer_menu(self):
        self.explorer_menu.setChecked(shell.is_in_explorer_menu())
