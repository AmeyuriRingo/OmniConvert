import os
import sys
import subprocess
import warnings
warnings.filterwarnings("ignore", message=".*fitz.*")
from PIL import Image
from PySide6.QtCore import QObject, Signal, QRunnable, Slot
import imageio_ffmpeg
import pandas as pd
import pypandoc
from pdf2docx import Converter as PdfConverter

class WorkerSignals(QObject):
    finished = Signal(str, bool, str, str)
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
            if not os.path.exists(self.file_path):
                raise FileNotFoundError("Файл не найден")
                
            base_name = os.path.basename(self.file_path)
            name, ext = os.path.splitext(base_name)
            ext = ext.lower()

            if self.output_dir is None:
                self.output_dir = os.path.dirname(self.file_path)

            suffix = ""
            if self.remove_bg: suffix = "_nobg"
            elif self.optimize and ext == '.pdf' and self.target_format == 'pdf': suffix = "_compressed"
            else: suffix = "_converted"
            
            output_file = os.path.join(self.output_dir, f"{name}{suffix}.{self.target_format}")
            
            image_exts = {'.png', '.jpg', '.jpeg', '.webp', '.bmp', '.gif', '.tiff'}
            media_exts = {'.mp4', '.mkv', '.avi', '.mov', '.webm', '.mp3', '.wav', '.flac', '.aac', '.ogg'}
            doc_exts = {'.pdf', '.docx', '.txt', '.md', '.html'}
            table_exts = {'.csv', '.xlsx'}
            
            if ext in image_exts:
                self._convert_image(output_file)
            elif ext in media_exts:
                self._convert_media(output_file)
            elif ext in doc_exts:
                self._convert_document(output_file, ext)
            elif ext in table_exts:
                self._convert_table(output_file, ext)
            else:
                raise ValueError(f"Формат {ext} пока не поддерживается.")
                
            self.signals.progress.emit(self.file_path, 100)
            self.signals.finished.emit(self.file_path, True, "Успешно", output_file)
        except Exception as e:
            import traceback
            print(f"Error converting {self.file_path}:", file=sys.stderr)
            traceback.print_exc(file=sys.stderr)
            self.signals.finished.emit(self.file_path, False, str(e), "")

    def _convert_image(self, output_file):
        import io
        input_data = None
        if self.remove_bg:
            from rembg import remove
            with open(self.file_path, 'rb') as i:
                raw_data = i.read()
            input_data = remove(raw_data)
            
        if input_data:
            img = Image.open(io.BytesIO(input_data))
        else:
            img = Image.open(self.file_path)
            
        with img:
            if self.target_format in ['jpg', 'jpeg'] and img.mode in ('RGBA', 'P', 'LA'):
                background = Image.new("RGB", img.size, (255, 255, 255))
                if len(img.split()) == 4:
                    background.paste(img, mask=img.split()[3])
                else:
                    background.paste(img)
                img = background
                
            save_kwargs = {}
            if self.optimize:
                if self.target_format in ['jpg', 'jpeg']:
                    save_kwargs = {'optimize': True, 'quality': 85}
                elif self.target_format == 'png':
                    save_kwargs = {'optimize': True}
                elif self.target_format == 'webp':
                    save_kwargs = {'method': 6, 'quality': 85}
            else:
                if self.target_format in ['jpg', 'jpeg', 'webp']:
                    save_kwargs = {'quality': 95}

            img.save(output_file, format=self.target_format.upper(), **save_kwargs)

    def _convert_document(self, output_file, ext):
        if ext == '.pdf':
            if self.target_format == 'pdf' and self.optimize:
                import pymupdf
                doc = pymupdf.open(self.file_path)
                doc.save(output_file, garbage=4, deflate=True)
                doc.close()
            elif self.target_format == 'docx':
                cv = PdfConverter(self.file_path)
                cv.convert(output_file)
                cv.close()
            else:
                raise ValueError("PDF можно конвертировать только в DOCX или сжать (выбрав PDF)")
        else:
            p_format = self.target_format
            if p_format == 'txt': p_format = 'plain'
            if p_format == 'md': p_format = 'markdown'
            pypandoc.convert_file(self.file_path, p_format, outputfile=output_file)

    def _convert_table(self, output_file, ext):
        if ext == '.csv' and self.target_format == 'xlsx':
            df = pd.read_csv(self.file_path)
            df.to_excel(output_file, index=False)
        elif ext == '.xlsx' and self.target_format == 'csv':
            df = pd.read_excel(self.file_path)
            df.to_csv(output_file, index=False)
        else:
            raise ValueError("Неподдерживаемая конвертация таблиц")

    def _convert_media(self, output_file):
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        
        if self.target_format == 'gif':
            cmd = [ffmpeg_exe, '-y', '-i', self.file_path, '-vf', 'fps=10,scale=640:-1:flags=lanczos', output_file]
        else:
            cmd = [ffmpeg_exe, '-y', '-i', self.file_path, output_file]
        
        process = subprocess.Popen(
            cmd, 
            stdout=subprocess.PIPE, 
            stderr=subprocess.PIPE, 
            creationflags=subprocess.CREATE_NO_WINDOW,
            universal_newlines=True,
            encoding='utf-8',
            errors='replace'
        )
        
        duration_secs = 0
        for line in process.stderr:
            if "Duration:" in line and duration_secs == 0:
                try:
                    time_str = line.split("Duration:")[1].split(",")[0].strip()
                    h, m, s = time_str.split(':')
                    duration_secs = float(h)*3600 + float(m)*60 + float(s)
                except: pass
                
            if "time=" in line and duration_secs > 0:
                try:
                    time_str = line.split("time=")[1].split()[0]
                    h, m, s = time_str.split(':')
                    current_secs = float(h)*3600 + float(m)*60 + float(s)
                    progress = int((current_secs / duration_secs) * 100)
                    if progress < 0: progress = 0
                    if progress > 99: progress = 99
                    self.signals.progress.emit(self.file_path, progress)
                except: pass
                
        process.wait()
        
        if process.returncode != 0:
            raise RuntimeError("Ошибка конвертации FFmpeg")
