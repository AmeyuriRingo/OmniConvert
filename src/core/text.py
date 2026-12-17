def read_text(path):
    """Читает текст в UTF-8, UTF-16 или Windows-1251 (так сохраняют старые программы)."""
    with open(path, "rb") as f:
        data = f.read()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = data.decode("utf-16")
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1251", "replace")
    return text.replace("\r\n", "\n")
