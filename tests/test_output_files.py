from concurrent.futures import ThreadPoolExecutor

from PIL import Image


def test_second_run_does_not_overwrite_the_first(tmp_path, convert):
    Image.new("RGB", (10, 10), "red").save(tmp_path / "a.png")
    _, _, first = convert(tmp_path / "a.png", "PNG")
    content = first["a_converted.png"].read_bytes()
    Image.new("RGB", (10, 10), "blue").save(tmp_path / "a.png")
    _, _, second = convert(tmp_path / "a.png", "PNG")
    assert list(second) == ["a_converted (2).png"]
    assert first["a_converted.png"].read_bytes() == content


def test_same_names_converted_at_once_give_separate_files(tmp_path):
    from core.converter import ConvertTask

    out = tmp_path / "out"
    out.mkdir()
    tasks = []
    for index in range(12):
        folder = tmp_path / str(index)
        folder.mkdir()
        Image.new("RGB", (10, 10), (index * 20, 0, 0)).save(folder / "a.png")
        tasks.append(ConvertTask(str(folder / "a.png"), "BMP", str(out)))
    with ThreadPoolExecutor(12) as pool:
        list(pool.map(lambda task: task.run(), tasks))
    reds = sorted(Image.open(p).getpixel((0, 0))[0] for p in out.iterdir())
    assert reds == [index * 20 for index in range(12)]
