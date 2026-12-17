import re
import subprocess

import imageio_ffmpeg

import samples


def test_avi_quality_is_close_to_the_source(tmp_path, convert):
    source = tmp_path / "hd.mp4"
    samples.make_video(source, "1280x720", 2, "mandelbrot")
    ok, message, created = convert(source, "AVI")
    assert ok, message
    # звук сдвигает AVI на доли секунды, поэтому сравниваем кадр с кадром, а не по времени
    by_frame = "[0:v]setpts=N/25/TB[a];[1:v]setpts=N/25/TB[b];[a][b]ssim"
    log = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-i", next(iter(created.values())), "-i", source,
                          "-lavfi", by_frame, "-f", "null", "-"], capture_output=True, text=True).stderr
    assert float(re.search(r"All:([\d.]+)", log).group(1)) > 0.97


def test_video_without_sound_explains_why_mp3_failed(tmp_path, convert):
    samples.ffmpeg("-f", "lavfi", "-i", "testsrc=s=160x120", "-t", 1, tmp_path / "silent.mp4")
    ok, message, created = convert(tmp_path / "silent.mp4", "MP3")
    assert not ok
    assert "звуковой дорожки" in message
    assert created == {}


def test_broken_video_has_a_human_explanation(tmp_path, convert):
    (tmp_path / "a.mp4").write_bytes(b"not a video")
    ok, message, created = convert(tmp_path / "a.mp4", "MKV")
    assert not ok
    assert "повреждён" in message
    assert created == {}
