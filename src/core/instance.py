"""Один экземпляр программы: повторный запуск передаёт файлы открытому окну и завершается.

Канал Windows с именем, которое может занять только один процесс, служит и замком, и почтой.
Qt здесь не нужен, поэтому второй запуск отдаёт файлы раньше, чем он загрузился бы. Это важно:
Проводник запускает программу отдельно для каждого выделенного файла.
"""
import ctypes
import hashlib
import json
import os
import threading
import time
from ctypes import wintypes
from multiprocessing.connection import Client, Listener

from core import settings

ANSWER_TIMEOUT = 5
ASFW_ANY = 0xFFFFFFFF
SYNCHRONIZE = 0x00100000
WAIT_OBJECT_0 = 0


class NotResponding(Exception):
    """Программа уже запущена, но файлы не принимает."""


def default_name():
    """Своё имя у каждой папки данных, а значит и у каждого пользователя Windows."""
    folder = os.path.normcase(os.path.abspath(settings.folder()))
    return "OmniConvert-" + hashlib.sha256(folder.encode()).hexdigest()[:16]


def address(name):
    return rf"\\.\pipe\{name}"


class Server:
    """Принимает сообщения в своём потоке и хранит их, пока окно не заберёт."""

    def __init__(self, name):
        self._address = address(name)
        self._listener = Listener(self._address, "AF_PIPE")  # PermissionError, если имя занято
        self._messages = []
        self._lock = threading.Lock()
        self._stopped = False
        self.closing = False              # новые сообщения уже не принимаются
        self.on_message = lambda: None    # вызывается из потока сервера
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def take(self):
        with self._lock:
            messages, self._messages = self._messages, []
        return messages

    def close(self):
        """Освобождает имя. Следующий запуск станет самостоятельной программой."""
        self.closing = True
        if self._stopped:
            return
        self._stopped = True
        try:
            Client(self._address, "AF_PIPE").close()  # будит поток, который ждёт подключения
        except OSError:
            pass
        self._thread.join(ANSWER_TIMEOUT)

    def _serve(self):
        while not self._stopped:
            try:
                with self._listener.accept() as connection:
                    self._receive(connection)
            except (OSError, EOFError, ValueError):  # отправитель исчез или прислал мусор
                continue
        self._listener.close()

    def _receive(self, connection):
        if not connection.poll(ANSWER_TIMEOUT):
            return
        # Только JSON: recv() распаковал бы pickle и мог бы выполнить чужой код
        message = json.loads(connection.recv_bytes().decode("utf-8"))
        if self.closing or not isinstance(message, dict):
            return  # без ответа отправитель поймёт, что сообщение не принято
        with self._lock:
            self._messages.append(message)
        connection.send_bytes(str(os.getpid()).encode())
        self.on_message()


def claim(name):
    """Делает этот процесс главным. None, если главный уже есть."""
    try:
        return Server(name)
    except PermissionError:
        return None


def send(name, message):
    """Передаёт сообщение запущенной программе. Возвращает номер её процесса или None, если не принято."""
    ctypes.windll.user32.AllowSetForegroundWindow(ASFW_ANY)  # иначе её окно только мигнёт на панели задач
    try:
        with Client(address(name), "AF_PIPE") as connection:
            connection.send_bytes(json.dumps(message).encode("utf-8"))
            if connection.poll(ANSWER_TIMEOUT):
                return int(connection.recv_bytes())
    except (OSError, EOFError, ValueError):
        pass
    return None


def claim_or_send(name, message, patience=30):
    """Server, если этот процесс стал главным, или None, если сообщение принял другой.

    Другой процесс может в эту секунду открываться или завершаться, поэтому попытки повторяются."""
    deadline = time.monotonic() + patience
    while True:
        server = claim(name)
        if server or send(name, message) is not None:
            return server
        if time.monotonic() > deadline:
            raise NotResponding
        time.sleep(0.05)


def quit_running(name, patience=30):
    """Просит запущенную программу выйти и ждёт. False, если она не успела."""
    pid = send(name, {"quit": True})
    return pid is None or wait_for_exit(pid, patience)


def wait_for_exit(pid, seconds):
    """Ждёт завершения процесса. False, если не дождались."""
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.WaitForSingleObject.argtypes = wintypes.HANDLE, wintypes.DWORD
    kernel32.CloseHandle.argtypes = wintypes.HANDLE,
    handle = kernel32.OpenProcess(SYNCHRONIZE, False, pid)
    if not handle:
        return True
    try:
        return kernel32.WaitForSingleObject(handle, int(seconds * 1000)) == WAIT_OBJECT_0
    finally:
        kernel32.CloseHandle(handle)
