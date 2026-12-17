"""Видео и аудио через FFmpeg."""
import collections
import re
import subprocess

from core.job import ConversionError
from core.tools import FFMPEG

FFMPEG_ARGS = {
    "gif": ["-vf", "fps=10,scale=640:-1:flags=lanczos"],
    # По умолчанию FFmpeg пишет AVI с очень низким битрейтом
    "avi": ["-c:v", "mpeg4", "-q:v", "3", "-c:a", "libmp3lame", "-q:a", "3"],
}


def convert_media(job):
    job.save("_converted", lambda out: run_ffmpeg(job, out))


def run_ffmpeg(job, output_file):
    cmd = [FFMPEG.path(), "-y", "-i", job.source, *FFMPEG_ARGS.get(job.target, []), output_file]
    duration = 0
    last_lines = collections.deque(maxlen=20)
    with job.process(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                     encoding="utf-8", errors="replace") as process:
        for line in process.stderr:
            last_lines.append(line.strip())
            if not duration:
                duration = ffmpeg_seconds("Duration:", line)
            elif "time=" in line:
                percent = int(ffmpeg_seconds("time=", line) / duration * 100)
                job.progress(min(percent, 99))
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
