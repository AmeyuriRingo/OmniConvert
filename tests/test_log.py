def test_log_keeps_earlier_runs(tmp_path):
    from core.log import open_log

    path = tmp_path / "log.txt"
    with open_log(str(path)) as log:
        log.write("первый запуск\n")
    with open_log(str(path)) as log:
        log.write("второй запуск\n")
    text = path.read_text(encoding="utf-8")
    assert "первый запуск" in text and "второй запуск" in text


def test_big_log_is_moved_aside_instead_of_growing(tmp_path):
    from core.log import MAX_SIZE, open_log

    path = tmp_path / "log.txt"
    path.write_text("x" * (MAX_SIZE + 1), encoding="utf-8")
    open_log(str(path)).close()
    assert path.stat().st_size < 1000
    assert (tmp_path / "log.txt.old").stat().st_size > MAX_SIZE
