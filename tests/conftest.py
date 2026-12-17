import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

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


@pytest.fixture
def convert(tmp_path):
    """Запускает настоящую конвертацию, возвращает (успех, сообщение, {имя: путь})."""
    from core.converter import ConvertTask

    out = tmp_path / "out"
    out.mkdir()

    def run(source, target, **options):
        results = []
        before = set(out.iterdir())
        task = ConvertTask(str(source), target, str(out), **options)
        task.signals.finished.connect(lambda *args: results.append(args))
        task.run()
        _, ok, message, _ = results[0]
        created = {p.name: p for p in sorted(set(out.iterdir()) - before)}
        return ok, message, created

    return run
