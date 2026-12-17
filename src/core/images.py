"""Изображения: Pillow и удаление фона нейросетью."""
import io
import os
import threading
from functools import lru_cache

from PIL import Image, ImageOps, ImageSequence

from core.tools import BACKGROUND_MODEL

PILLOW_FORMAT = {"jpg": "JPEG"}
# Параметры сжатия. Формата нет в списке: галочка «Сжать файлы» на него не действует
COMPRESSION = {
    "JPG": {"optimize": True, "quality": 85},
    "PNG": {"compress_level": 9},  # optimize=True в Pillow 12 бывает больше обычного
    "WEBP": {"method": 6, "quality": 85},
}


def convert_image(job):
    job.save("_converted", lambda out: write_image(job, job.source, out))


_session_lock = threading.Lock()


def background_session():
    """Модель из сборки, загруженная один раз на все изображения. Ничего не скачивает."""
    path = BACKGROUND_MODEL.path()
    with _session_lock:
        return _load_session(path)


@lru_cache(maxsize=1)
def _load_session(path):
    from rembg import new_session  # загружается секунды, поэтому только когда понадобится

    # rembg ищет модели по имени в папке U2NET_HOME и скачивает недостающие; файл уже на месте
    os.environ["U2NET_HOME"] = os.path.dirname(path)
    return new_session(os.path.splitext(os.path.basename(path))[0])


def remove_background(job):
    session = background_session()  # сначала: библиотеки компонента становятся видны только тут
    from rembg import remove

    job.check()
    with open(job.source, "rb") as f:
        result = remove(f.read(), session=session)
    job.check()
    job.save("_nobg", lambda out: write_image(job, io.BytesIO(result), out))


def write_image(job, source, output_file):
    target = job.target
    options = save_options(job)
    with Image.open(source) as img:
        if target in ("gif", "webp") and img.format in ("GIF", "WEBP") and getattr(img, "is_animated", False):
            options["save_all"] = True
            options["duration"] = [frame.info.get("duration", 100) for frame in ImageSequence.Iterator(img)]
            if "loop" in img.info:
                options["loop"] = img.info["loop"]
            elif target == "webp":
                options["loop"] = 1  # GIF без этой метки проигрывается один раз
            img.seek(0)
        else:
            img = ImageOps.exif_transpose(img)
            if target == "jpg":
                img = without_transparency(img)
            elif img.mode == "CMYK":
                img = img.convert("RGB")
        img.save(output_file, format=PILLOW_FORMAT.get(target, target.upper()), **options)


def save_options(job):
    if job.optimize:
        return dict(COMPRESSION.get(job.target.upper(), {}))
    return {"quality": 95} if job.target in ("jpg", "webp") else {}


def without_transparency(img):
    if img.mode in ("RGBA", "LA", "PA", "P") or "transparency" in img.info:
        img = img.convert("RGBA")
        background = Image.new("RGB", img.size, (255, 255, 255))
        background.paste(img, mask=img.getchannel("A"))
        return background
    return img if img.mode in ("RGB", "L", "CMYK") else img.convert("RGB")
