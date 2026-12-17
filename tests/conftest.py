import os
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# Компонент удаления фона, поставленный на этом компьютере, в тестах не участвует
os.environ["OMNICONVERT_DATA"] = tempfile.mkdtemp(prefix="omniconvert-data-")

import pytest
from PySide6.QtWidgets import QApplication

import samples


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(scope="session")
def sample_dir(tmp_path_factory):
    """Один образец на каждый поддерживаемый тип файла."""
    folder = tmp_path_factory.mktemp("samples")
    samples.create_all(folder)
    return folder


@pytest.fixture(scope="session")
def long_video(tmp_path_factory):
    """Видео, которое перекодируется в WEBM дольше, чем идёт любой тест."""
    path = tmp_path_factory.mktemp("long") / "long.mp4"
    samples.make_video(path, "640x360", 120)
    return path


@pytest.fixture
def out(tmp_path):
    folder = tmp_path / "out"
    folder.mkdir()
    return folder


@pytest.fixture
def convert(out):
    """Запускает настоящую конвертацию, возвращает (успех, сообщение, {имя: путь})."""
    from core.tasks import ConvertTask, Status

    def run(source, target, **options):
        before = set(out.iterdir())
        task = ConvertTask(str(source), target, str(out), **options)
        task.run()
        created = {p.name: p for p in sorted(set(out.iterdir()) - before)}
        return task.status is Status.DONE, task.message, created

    return run
