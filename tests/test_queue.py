"""Очередь: тяжёлых задач не больше двух сразу, лёгкие их не ждут."""
import threading
import time

import pytest

from core.job import Job


@pytest.fixture
def queue(app):
    from core.tasks import TaskQueue

    queue = TaskQueue()
    yield queue
    assert queue.shut_down()


def wait_for(app, condition, seconds=10):
    deadline = time.time() + seconds
    while not condition():
        assert time.time() < deadline, "не дождались"
        app.processEvents()
        time.sleep(0.005)


class Blocker:
    """Работа, которая идёт, пока её не отпустят."""

    def __init__(self):
        self.release = threading.Event()
        self.active = self.peak = 0
        self.lock = threading.Lock()

    def __call__(self, job):
        with self.lock:
            self.active += 1
            self.peak = max(self.peak, self.active)
        while not self.release.wait(0.01):
            job.check()
        with self.lock:
            self.active -= 1


def test_two_heavy_tasks_at_once_and_light_ones_do_not_wait(app, queue):
    from core.tasks import Status, Task

    videos = Blocker()
    heavy = [Task(Job("v.mp4", "MKV"), videos, heavy=True) for _ in range(5)]
    light = [Task(Job("a.png", "JPG"), lambda job: None) for _ in range(5)]
    for task in heavy + light:
        queue.start(task)
    wait_for(app, lambda: all(task.status is Status.DONE for task in light))
    wait_for(app, lambda: videos.active == 2)
    time.sleep(0.1)
    assert videos.peak == 2
    videos.release.set()
    wait_for(app, lambda: not queue.busy)
    assert videos.peak == 2
    assert all(task.status is Status.DONE for task in heavy)


@pytest.mark.parametrize("name,target,heavy", [
    ("a.mp4", "MKV", True), ("a.mp4", "GIF", True), ("a.mp4", "MP3", True),
    ("a.mp3", "WAV", False), ("a.png", "JPG", False), ("a.docx", "MD", False)])
def test_video_is_heavy(name, target, heavy):
    from core.tasks import ConvertTask

    assert ConvertTask(name, target).heavy is heavy


def test_cancel_reports_every_task_once_and_waiting_ones_at_once(app, queue):
    from core.tasks import Status, Task

    videos, ended = Blocker(), []
    queue.ended.connect(ended.append)
    tasks = [Task(Job("v.mp4", "MKV"), videos, heavy=True) for _ in range(6)]
    for task in tasks:
        queue.start(task)
    wait_for(app, lambda: videos.active == 2)
    queue.cancel_all()
    assert len(ended) == 4  # ожидающие сняты сразу, без участия потоков
    wait_for(app, lambda: not queue.busy)
    assert sorted(map(id, ended)) == sorted(map(id, tasks))
    assert all(task.status is Status.CANCELLED for task in tasks)


def test_shut_down_gives_up_on_work_that_cannot_be_interrupted(app):
    from core.tasks import Task, TaskQueue

    queue, release = TaskQueue(), threading.Event()
    queue.start(Task(Job("a.png", "PNG"), lambda job: release.wait(30)))
    started = time.time()
    assert not queue.shut_down(patience=0.3)
    assert time.time() - started < 2
    release.set()


def test_shut_down_waits_for_a_file_being_written(app, tmp_path):
    from core.tasks import Task, TaskQueue

    def slow(output_file):
        with open(output_file, "wb") as f:
            f.write(b"half")
            f.flush()
            time.sleep(1)

    queue = TaskQueue()
    task = Task(Job(str(tmp_path / "a.png"), "PNG"), lambda job: job.save("_converted", slow))
    queue.start(task)
    wait_for(app, lambda: task.job.is_writing)
    assert queue.shut_down(patience=0.1)
    assert list(tmp_path.iterdir()) == []
