"""Документы: Pandoc, pdf2docx и PyMuPDF."""
import functools
import html
import os
import re
import subprocess
import warnings

warnings.filterwarnings("ignore", message=".*fitz.*")
import pymupdf
from pdf2docx import Converter as PdfConverter

from core.job import ConversionError, friendly_error
from core.text import read_text
from core.tools import PANDOC

# Расширение файла или формат результата -> имя формата в Pandoc
PANDOC_READER = {".docx": "docx", ".md": "markdown", ".html": "html", ".txt": "html"}  # TXT: см. text_as_html
PANDOC_WRITER = {"DOCX": "docx", "TXT": "plain", "MD": "markdown", "HTML": "html"}


def convert_document(job):
    ext = os.path.splitext(job.source)[1].lower()
    if ext != ".txt":
        job.save("_converted", lambda out: run_pandoc(job, out, PANDOC_READER[ext]))
        return
    text = read_text(job.source)
    if job.target == "txt":
        job.save("_converted", lambda out: write_text(out, text))
    else:
        job.save("_converted", lambda out: run_pandoc(job, out, PANDOC_READER[ext], text_as_html(text)))


def write_text(output_file, text):
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(text)


def text_as_html(text):
    """Через HTML, а не Markdown: символы вроде # и * остаются обычным текстом."""
    paragraphs = [p.strip("\n") for p in re.split(r"\n[ \t]*\n", text) if p.strip()]
    return "".join(f"<p>{html.escape(p)}</p>".replace("\n", "<br/>") for p in paragraphs)


def run_pandoc(job, output_file, reader, text=None):
    cmd = [PANDOC.path(), "--quiet", "--wrap=none", "-f", reader, "-t", PANDOC_WRITER[job.target.upper()],
           "-o", os.path.abspath(output_file)]
    if job.target == "html":
        cmd += ["--standalone", "--metadata", f"pagetitle={job.stem}"]
    if text is None:
        cmd.append(os.path.abspath(job.source))
    # Рабочая папка нужна, чтобы нашлись картинки с относительными путями
    with job.process(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                     cwd=os.path.dirname(os.path.abspath(job.source))) as process:
        _, errors = process.communicate((text or "").encode("utf-8"))
    if process.returncode != 0:
        raise ConversionError(f"Pandoc не смог прочитать файл. {errors.decode('utf-8', 'replace').strip()}".strip())


def compress_pdf(job):
    def write(output_file):
        with pymupdf.open(job.source) as doc:
            doc.save(output_file, garbage=4, deflate=True)

    job.save("_compressed", write)


def pdf_to_docx(job):
    job.save("_converted", lambda out: write_docx(job, out))


def write_docx(job, output_file):
    converter = PdfConverter(job.source)
    try:
        settings = converter.default_settings
        converter.load_pages()
        # Каждую страницу берут трижды: при разборе документа, при разборе страницы и при записи.
        # Перед каждым шагом проверяем отмену: иначе книга в сотни страниц не останавливается минутами
        steps = len(converter.pages) * 3
        done = iter(range(1, 10 ** 9))

        def step():
            job.check()
            job.progress(min(next(done) * 100 // steps, 99))

        def cancellable(method):
            @functools.wraps(method)
            def run(*args, **kwargs):
                step()
                return method(*args, **kwargs)
            return run

        converter._fitz_doc = CancellableDocument(converter.fitz_doc, step)
        for page in converter.pages:
            page.parse = cancellable(page.parse)
            page.make_docx = cancellable(page.make_docx)
        converter.parse_document(**settings).parse_pages(**settings).make_docx(output_file, **settings)
    finally:
        converter.close()


class CancellableDocument:
    """PDF, который перед выдачей каждой страницы вызывает step()."""

    def __init__(self, document, step):
        self._document = document
        self._step = step

    def __getitem__(self, index):
        self._step()
        return self._document[index]

    def __len__(self):
        return len(self._document)

    def __iter__(self):
        return iter(self._document)

    def __getattr__(self, name):
        return getattr(self._document, name)


def merge_pdfs(job, paths):
    with pymupdf.open() as merged:
        for number, path in enumerate(paths):
            job.check()
            job.progress(number * 100 // len(paths))
            try:
                with pymupdf.open(path) as doc:
                    merged.insert_pdf(doc)
            except Exception as e:
                raise ConversionError(f"{os.path.basename(path)}: {friendly_error(e)}") from e
        job.save_as("Merged_Document", merged.save)
