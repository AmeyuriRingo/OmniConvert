"""Отмена останавливает работу быстро и не оставляет на диске ничего лишнего."""
import threading
import time

import pymupdf
import pytest

import samples


@pytest.fixture
def start(out):
    """Запускает конвертацию в потоке, возвращает (задачу, поток)."""
    from core.tasks import ConvertTask

    def run(source, target):
        task = ConvertTask(str(source), target, str(out))
        thread = threading.Thread(target=task.run)
        thread.start()
        return task, thread

    return run


def wait_for(condition, seconds=20):
    deadline = time.time() + seconds
    while not condition():
        assert time.time() < deadline, "не дождались"
        time.sleep(0.01)


def assert_stops(task, thread, out):
    from core.tasks import Status

    task.cancel()
    thread.join(5)
    assert not thread.is_alive()
    assert task.status is Status.CANCELLED
    assert list(out.iterdir()) == []


def test_running_ffmpeg_is_stopped(start, out, long_video):
    task, thread = start(long_video, "WEBM")
    wait_for(lambda: any(p.stat().st_size for p in out.iterdir()))
    assert_stops(task, thread, out)


def test_running_pandoc_is_stopped(start, out, tmp_path):
    (tmp_path / "big.md").write_text("# a *b* [c](d)\n\n" * 400_000, encoding="utf-8")
    task, thread = start(tmp_path / "big.md", "HTML")
    wait_for(lambda: task.job.process_is_running)
    time.sleep(0.5)
    assert thread.is_alive(), "Pandoc закончил раньше отмены, образец слишком мал"
    assert_stops(task, thread, out)


def test_pdf_to_docx_stops_between_pages(start, out, tmp_path):
    with pymupdf.open() as pdf:
        for _ in range(100):
            page = pdf.new_page()
            for line in range(40):
                page.insert_text((72, 72 + line * 16), "Hello world " * 5)
        pdf.save(tmp_path / "big.pdf")
    task, thread = start(tmp_path / "big.pdf", "DOCX")
    wait_for(lambda: task.job.percent > 0)
    assert task.job.percent < 30, "отмена проверяется уже при разборе документа"
    assert_stops(task, thread, out)


def test_sheets_saved_before_the_cancel_are_removed(out, tmp_path):
    from core.tasks import ConvertTask, Status

    samples.make_xlsx(tmp_path / "book.xlsx", {"A": [["a"]], "B": [["b"]]})
    task = ConvertTask(str(tmp_path / "book.xlsx"), "CSV", str(out))
    save = task.job.save

    def save_then_cancel(*args):
        save(*args)
        assert len(list(out.iterdir())) == 1
        task.cancel()

    task.job.save = save_then_cancel
    task.run()
    assert task.status is Status.CANCELLED
    assert list(out.iterdir()) == []


def test_task_cancelled_before_the_start_does_nothing(out, sample_dir):
    from core.tasks import ConvertTask, Status

    task = ConvertTask(str(sample_dir / "image.png"), "JPG", str(out))
    task.cancel()
    task.run()
    assert task.status is Status.CANCELLED
    assert list(out.iterdir()) == []
