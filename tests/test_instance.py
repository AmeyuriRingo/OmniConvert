"""Один экземпляр: повторный запуск передаёт файлы открытой программе."""
import os
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import pytest

from core import instance

SRC = str(Path(__file__).parents[1] / "src")


@pytest.fixture
def name():
    return f"OmniConvert-test-{uuid.uuid4().hex}"


@pytest.fixture
def primary(name):
    server = instance.claim(name)
    yield server
    server.close()


def received(server, count, seconds=10):
    deadline = time.time() + seconds
    messages = []
    while len(messages) < count:
        assert time.time() < deadline, f"пришло {len(messages)} из {count}"
        messages += server.take()
        time.sleep(0.01)
    return messages


def test_only_the_first_claim_succeeds(name, primary):
    assert primary is not None
    assert instance.claim(name) is None


def test_name_is_free_again_after_the_first_instance_closes(name):
    instance.claim(name).close()
    second = instance.claim(name)
    assert second is not None
    second.close()


def test_files_reach_the_running_instance(name, primary):
    assert instance.send(name, {"files": ["C:\\Фото\\кот [1].png"]}) == os.getpid()
    assert received(primary, 1) == [{"files": ["C:\\Фото\\кот [1].png"]}]


def test_messages_wait_until_someone_takes_them(name, primary):
    """Файлы второго запуска не теряются, пока окно первого ещё открывается."""
    for number in range(3):
        instance.send(name, {"files": [str(number)]})
    assert received(primary, 3) == [{"files": [str(n)]} for n in range(3)]


def test_server_announces_messages(name):
    announced = threading.Event()
    server = instance.claim(name)
    server.on_message = announced.set
    instance.send(name, {"files": ["a"]})
    assert announced.wait(5)
    server.close()


def test_send_without_a_running_instance_returns_none(name):
    assert instance.send(name, {"files": []}) is None


def test_closing_instance_does_not_accept_files(name):
    """Иначе файлы пропали бы вместе с завершающейся программой."""
    server = instance.claim(name)
    server.close()
    assert instance.send(name, {"files": ["a"]}) is None
    assert server.take() == []


def test_garbage_does_not_stop_the_server(name, primary):
    from multiprocessing.connection import Client

    with Client(instance.address(name), "AF_PIPE") as connection:
        connection.send_bytes(b"\xff not json")
    with Client(instance.address(name), "AF_PIPE"):
        pass
    instance.send(name, {"files": ["a"]})
    assert received(primary, 1) == [{"files": ["a"]}]


def test_message_is_not_unpickled(name, primary, tmp_path):
    """Посторонняя программа не должна выполнить код через наш канал."""
    from multiprocessing.connection import Client

    marker = tmp_path / "marker"

    class Evil:
        def __reduce__(self):
            return os.mkdir, (str(marker),)

    with Client(instance.address(name), "AF_PIPE") as connection:
        connection.send(Evil())
    instance.send(name, {"files": []})
    received(primary, 1)
    assert not marker.exists()


RACE = """
import sys, time
sys.path.insert(0, sys.argv[1])
from core import instance
server = instance.claim_or_send(sys.argv[2], {"files": [sys.argv[3]]})
if server:
    print("primary", flush=True)
    files, deadline = [sys.argv[3]], time.time() + 20
    while len(files) < int(sys.argv[4]) and time.time() < deadline:
        files += [f for m in server.take() for f in m["files"]]
        time.sleep(0.01)
    print(*sorted(files), flush=True)
    server.close()
"""


def test_simultaneous_launches_end_up_in_one_instance(name):
    """Проводник запускает программу отдельно для каждого выделенного файла."""
    count = 8
    processes = [subprocess.Popen([sys.executable, "-c", RACE, SRC, name, f"f{n}", str(count)],
                                  stdout=subprocess.PIPE, text=True) for n in range(count)]
    outputs = [p.communicate(timeout=40)[0].split() for p in processes]
    assert all(p.returncode == 0 for p in processes)
    winners = [out for out in outputs if out]
    assert winners == [["primary", *(f"f{n}" for n in range(count))]]


def test_launch_takes_over_when_the_old_instance_is_shutting_down(name):
    old = instance.claim(name)
    threading.Timer(0.3, old.close).start()
    old.closing = True  # уже не принимает файлы, но канал ещё занят
    new = instance.claim_or_send(name, {"files": ["a"]}, patience=10)
    assert new is not None
    new.close()


def test_launch_gives_up_on_a_hung_instance(name, primary):
    primary.closing = True
    with pytest.raises(instance.NotResponding):
        instance.claim_or_send(name, {"files": ["a"]}, patience=0.5)


def test_different_data_folders_are_different_instances(monkeypatch, tmp_path):
    monkeypatch.setenv("OMNICONVERT_DATA", str(tmp_path / "a"))
    first = instance.default_name()
    monkeypatch.setenv("OMNICONVERT_DATA", str(tmp_path / "b"))
    assert instance.default_name() != first
    monkeypatch.setenv("OMNICONVERT_DATA", str(tmp_path / "A"))
    assert instance.default_name() == first


def test_module_does_not_load_qt():
    """Второй запуск должен отдать файлы и выйти быстрее, чем загрузится Qt."""
    code = "import sys; sys.path.insert(0, sys.argv[1]); from core import instance; " \
           "print(any(m.startswith('PySide6') for m in sys.modules))"
    out = subprocess.run([sys.executable, "-c", code, SRC], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"


def test_waiting_for_exit_of_a_process():
    process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(0.5)"])
    assert instance.wait_for_exit(process.pid, 0.05) is False
    assert instance.wait_for_exit(process.pid, 10) is True
    process.wait()
