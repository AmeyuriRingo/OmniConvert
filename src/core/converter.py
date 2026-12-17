import collections
import csv
import datetime
import html
import io
import itertools
import os
import re
import subprocess
import sys
import traceback
import uuid
import warnings
import zipfile

warnings.filterwarnings("ignore", message=".*fitz.*")
import imageio_ffmpeg
import openpyxl
import pymupdf
import pypandoc
from pdf2docx import Converter as PdfConverter
from PIL import Image, ImageOps, ImageSequence, UnidentifiedImageError
from PySide6.QtCore import QObject, QRunnable, Signal, Slot

from core import formats

PILLOW_FORMAT = {"jpg": "JPEG"}
PANDOC_READER = {".docx": "docx", ".md": "markdown", ".html": "html"}
PANDOC_WRITER = {"docx": "docx", "txt": "plain", "md": "markdown", "html": "html"}
FFMPEG_ARGS = {
    "gif": ["-vf", "fps=10,scale=640:-1:flags=lanczos"],
    # По умолчанию FFmpeg пишет AVI с очень низким битрейтом
    "avi": ["-c:v", "mpeg4", "-q:v", "3", "-c:a", "libmp3lame", "-q:a", "3"],
}
# Больше 15 знаков Excel не хранит точно, ведущие нули отбрасывает
NUMBER = re.compile(r"-?(0|[1-9]\d*)(\.\d+)?")


class ConversionError(Exception):
    """Ошибка с текстом, который можно показать пользователю."""


def friendly_error(error):
    if isinstance(error, ConversionError):
        return str(error)
    if isinstance(error, UnidentifiedImageError):
        return "Файл повреждён или это не изображение"
    if isinstance(error, (pymupdf.FileDataError, zipfile.BadZipFile)):
        return "Файл повреждён или его формат не соответствует расширению"
    if isinstance(error, PermissionError):
        return "Нет доступа к файлу или папке. Возможно, файл открыт в другой программе"
    return str(error) or type(error).__name__


class WorkerSignals(QObject):
    finished = Signal(str, bool, str, list)  # файл, успех, сообщение, созданные файлы
    progress = Signal(str, int)


class ConvertTask(QRunnable):
    def __init__(self, file_path, target_format, output_dir=None, optimize=False, remove_bg=False):
        super().__init__()
        self.file_path = file_path
        self.target_format = target_format.lower()
        self.output_dir = output_dir
        self.optimize = optimize
        self.remove_bg = remove_bg
        self.signals = WorkerSignals()

    @Slot()
    def run(self):
        try:
            outputs = self._convert()
        except Exception as e:
            print(f"Error converting {self.file_path}:", file=sys.stderr)
            traceback.print_exc(file=sys.stderr)
            self.signals.finished.emit(self.file_path, False, friendly_error(e), [])
        else:
            self.signals.progress.emit(self.file_path, 100)
            self.signals.finished.emit(self.file_path, True, "Успешно", outputs)

    def _convert(self):
        if not os.path.exists(self.file_path):
            raise ConversionError("Файл не найден")
        if self.output_dir is None:
            self.output_dir = os.path.dirname(self.file_path)

        kind = formats.category(self.file_path)
        if self.target_format.upper() not in formats.targets(self.file_path):
            ext = formats.extension(self.file_path) or "без расширения"
            raise ConversionError(f"Конвертация {ext} → {self.target_format.upper()} не поддерживается")
        if kind == "image":
            return [self._save("_nobg" if self.remove_bg else "_converted", self._convert_image)]
        if kind in ("video", "audio"):
            return [self._save("_converted", self._convert_media)]
        if kind == "doc":
            return [self._convert_document()]
        return self._convert_table()

    # ------------------------------------------------------------ запись результата

    def _save(self, suffix, write):
        """Пишет во временный файл и даёт ему свободное имя: готовые файлы не перезаписываются,
        недописанные не остаются."""
        stem = os.path.splitext(os.path.basename(self.file_path))[0] + suffix
        temp = os.path.join(self.output_dir, f".{uuid.uuid4().hex}.part.{self.target_format}")
        try:
            write(temp)
            for number in itertools.count(1):
                name = stem if number == 1 else f"{stem} ({number})"
                target = os.path.join(self.output_dir, f"{name}.{self.target_format}")
                try:
                    os.rename(temp, target)  # в Windows не заменяет существующий файл
                    return target
                except FileExistsError:
                    continue
        finally:
            if os.path.exists(temp):
                os.remove(temp)

    # ------------------------------------------------------------ изображения

    def _convert_image(self, output_file):
        source = self.file_path
        if self.remove_bg:
            from rembg import remove
            with open(self.file_path, 'rb') as f:
                source = io.BytesIO(remove(f.read()))

        target = self.target_format
        options = self._image_options()
        with Image.open(source) as img:
            if target in ('gif', 'webp') and img.format in ('GIF', 'WEBP') and getattr(img, 'is_animated', False):
                options['save_all'] = True
                options['duration'] = [frame.info.get('duration', 100) for frame in ImageSequence.Iterator(img)]
                if 'loop' in img.info:
                    options['loop'] = img.info['loop']
                elif target == 'webp':
                    options['loop'] = 1  # GIF без этой метки проигрывается один раз
                img.seek(0)
            else:
                img = ImageOps.exif_transpose(img)
                if target == 'jpg':
                    img = self._without_transparency(img)
                elif img.mode == 'CMYK':
                    img = img.convert('RGB')
            img.save(output_file, format=PILLOW_FORMAT.get(target, target.upper()), **options)

    def _image_options(self):
        if not self.optimize:
            return {'quality': 95} if self.target_format in ('jpg', 'webp') else {}
        return {
            'jpg': {'optimize': True, 'quality': 85},
            'png': {'optimize': True},
            'webp': {'method': 6, 'quality': 85},
        }.get(self.target_format, {})

    @staticmethod
    def _without_transparency(img):
        if img.mode in ('RGBA', 'LA', 'PA', 'P') or 'transparency' in img.info:
            img = img.convert('RGBA')
            background = Image.new('RGB', img.size, (255, 255, 255))
            background.paste(img, mask=img.getchannel('A'))
            return background
        return img if img.mode in ('RGB', 'L', 'CMYK') else img.convert('RGB')

    # ------------------------------------------------------------ документы

    def _convert_document(self):
        ext = formats.extension(self.file_path)
        if ext == '.pdf':
            if self.target_format == 'pdf':
                return self._save("_compressed", self._compress_pdf)
            return self._save("_converted", self._pdf_to_docx)
        if ext == '.txt':
            return self._save("_converted", self._convert_text)
        return self._save("_converted", lambda out: self._run_pandoc(out, PANDOC_READER[ext]))

    def _compress_pdf(self, output_file):
        with pymupdf.open(self.file_path) as doc:
            doc.save(output_file, garbage=4, deflate=True)

    def _pdf_to_docx(self, output_file):
        converter = PdfConverter(self.file_path)
        try:
            converter.convert(output_file)
        finally:
            converter.close()

    def _convert_text(self, output_file):
        text = read_text(self.file_path)
        if self.target_format == 'txt':
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(text)
            return
        # Через HTML, а не Markdown: символы вроде # и * остаются обычным текстом
        paragraphs = [p.strip('\n') for p in re.split(r'\n[ \t]*\n', text) if p.strip()]
        markup = ''.join(f"<p>{html.escape(p)}</p>".replace('\n', '<br/>') for p in paragraphs)
        self._run_pandoc(output_file, 'html', markup)

    def _run_pandoc(self, output_file, reader, text=None):
        try:
            pandoc = pypandoc.get_pandoc_path()
        except OSError as e:
            raise ConversionError("Не найден Pandoc, без него документы не конвертируются") from e
        cmd = [pandoc, '--quiet', '--wrap=none', '-f', reader, '-t', PANDOC_WRITER[self.target_format],
               '-o', os.path.abspath(output_file)]
        if self.target_format == 'html':
            title = os.path.splitext(os.path.basename(self.file_path))[0]
            cmd += ['--standalone', '--metadata', f'pagetitle={title}']
        if text is None:
            cmd.append(os.path.abspath(self.file_path))
        # Рабочая папка нужна, чтобы нашлись картинки с относительными путями
        result = subprocess.run(cmd, input=(text or '').encode('utf-8'), capture_output=True,
                                cwd=os.path.dirname(os.path.abspath(self.file_path)),
                                creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode != 0:
            details = result.stderr.decode('utf-8', 'replace').strip()
            raise ConversionError(f"Pandoc не смог прочитать файл. {details}".strip())

    # ------------------------------------------------------------ таблицы

    def _convert_table(self):
        if self.target_format == 'xlsx':
            return [self._save("_converted", self._csv_to_xlsx)]
        book = openpyxl.load_workbook(self.file_path, data_only=True)
        sheets = [(sheet.title, sheet_rows(sheet)) for sheet in book.worksheets]
        sheets = [(title, rows) for title, rows in sheets if rows] or sheets[:1]
        outputs = []
        for title, rows in sheets:
            suffix = "_converted" if len(sheets) == 1 else "_converted_" + re.sub(r'[<>|"]', '_', title)
            outputs.append(self._save(suffix, lambda out, rows=rows: write_csv(out, rows)))
        return outputs

    def _csv_to_xlsx(self, output_file):
        rows = read_csv(self.file_path)
        width = max(map(len, rows), default=0)
        numeric = [is_number_column([row[i] for row in rows[1:] or rows if i < len(row)]) for i in range(width)]
        book = openpyxl.Workbook()
        for r, row in enumerate(rows, 1):
            for c, value in enumerate(row, 1):
                if value == '':
                    continue
                cell = book.active.cell(r, c)
                if numeric[c - 1] and NUMBER.fullmatch(value):
                    cell.value = float(value) if '.' in value else int(value)
                else:
                    cell.value = value
                    cell.data_type = 's'  # иначе "=1+1" станет формулой
        book.save(output_file)

    # ------------------------------------------------------------ видео и аудио

    def _convert_media(self, output_file):
        cmd = [imageio_ffmpeg.get_ffmpeg_exe(), '-y', '-i', self.file_path,
               *FFMPEG_ARGS.get(self.target_format, []), output_file]
        process = subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW,
            universal_newlines=True,
            encoding='utf-8',
            errors='replace'
        )

        duration = 0
        last_lines = collections.deque(maxlen=20)
        for line in process.stderr:
            last_lines.append(line.strip())
            if not duration:
                duration = ffmpeg_seconds("Duration:", line)
            elif "time=" in line:
                percent = int(ffmpeg_seconds("time=", line) / duration * 100)
                self.signals.progress.emit(self.file_path, min(percent, 99))
        process.wait()

        if process.returncode != 0:
            raise ConversionError(ffmpeg_error(list(last_lines)))


def ffmpeg_seconds(label, line):
    match = re.search(re.escape(label) + r"\s*(\d+):(\d+):(\d+(?:\.\d+)?)", line)
    if not match:
        return 0
    hours, minutes, seconds = map(float, match.groups())
    return hours * 3600 + minutes * 60 + seconds


def ffmpeg_error(lines):
    log = "\n".join(lines)
    if "does not contain any stream" in log or "matches no streams" in log:
        return "В файле нет звуковой дорожки"
    if "Invalid data found when processing input" in log or "moov atom not found" in log:
        return "Файл повреждён или его формат не соответствует расширению"
    return "FFmpeg: " + next((line for line in reversed(lines) if line), "неизвестная ошибка")


def read_text(path):
    """Читает текст в UTF-8, UTF-16 или Windows-1251 (так сохраняют старые программы)."""
    with open(path, 'rb') as f:
        data = f.read()
    if data.startswith((b'\xff\xfe', b'\xfe\xff')):
        text = data.decode('utf-16')
    else:
        try:
            text = data.decode('utf-8-sig')
        except UnicodeDecodeError:
            text = data.decode('cp1251', 'replace')
    return text.replace('\r\n', '\n')


def read_csv(path):
    text = read_text(path)

    def parse(delimiter, limit=None):
        return list(itertools.islice(csv.reader(io.StringIO(text), delimiter=delimiter), limit))

    def columns(delimiter):
        """Сколько столбцов есть в каждой из первых строк при таком разделителе."""
        return min((len(row) for row in parse(delimiter, 20) if row), default=0)

    return parse(max(',;\t|', key=columns))


def is_number_column(values):
    values = [v for v in values if v != '']
    return bool(values) and all(
        NUMBER.fullmatch(v) and sum(ch.isdigit() for ch in v) <= 15 for v in values)


def sheet_rows(sheet):
    rows = [list(row) for row in sheet.iter_rows(values_only=True)]
    while rows and all(value is None for value in rows[-1]):
        rows.pop()
    return rows


def write_csv(path, rows):
    def plain(value):
        if isinstance(value, datetime.datetime) and value.time() == datetime.time():
            return value.date()
        return value

    with open(path, 'w', encoding='utf-8', newline='') as f:
        csv.writer(f).writerows([plain(value) for value in row] for row in rows)
