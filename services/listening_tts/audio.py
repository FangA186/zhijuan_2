"""ffmpeg helpers: silence, deterministic trial music and MP3 concatenation."""
from __future__ import annotations

import shutil
import subprocess


class MediaError(RuntimeError):
    """ffmpeg is unavailable or a media command failed."""


def ffmpeg_binary():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
    path = shutil.which("ffmpeg")
    if not path:
        raise MediaError("未找到 ffmpeg：请安装 ffmpeg 或 imageio-ffmpeg 后重试")
    return path


def run_args(args, *, timeout=300):
    binary = ffmpeg_binary()
    command = [binary, "-hide_banner", "-loglevel", "error", "-y", *args]
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, timeout=timeout)
    if result.returncode != 0:
        raise MediaError("ffmpeg 处理失败：" + (result.stderr or "")[-1200:])


def silence(seconds, output):
    run_args(["-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", f"{float(seconds):.2f}",
              "-ar", "44100", "-ac", "1", "-c:a", "libmp3lame", "-b:a", "192k", str(output)])


NOTES = (
    (0.0, 523.25), (0.8, 659.25), (1.6, 783.99), (2.4, 1046.50),
    (3.4, 880.00), (4.2, 783.99), (5.0, 659.25), (6.0, 523.25),
    (7.0, 587.33), (7.8, 659.25), (8.6, 783.99), (9.4, 659.25),
    (10.4, 587.33), (11.2, 523.25), (12.2, 659.25), (13.2, 523.25),
)


def music(output, seconds=16):
    """Deterministic 16-second music-box cue; generated locally, never downloaded."""
    seconds = float(seconds) if 8 <= float(seconds) <= 60 else 16.0
    filters, inputs = [], []
    for index, (start, freq) in enumerate(NOTES):
        filters.append(
            f"sine=f={freq}:d=1.2,adelay={int(start * 1000)}|{int(start * 1000)},"
            f"afade=t=in:st={start:.2f}:d=0.08,afade=t=out:st={start + 0.05:.2f}:d=1.15[n{index}]")
        inputs.append(f"[n{index}]")
    chain = "".join(inputs) + (f"amix=inputs={len(NOTES)}:normalize=0,volume=0.45,"
                               f"afade=t=in:st=0:d=0.5,afade=t=out:st={seconds - 1.5:.2f}:d=1.5[out]")
    run_args(["-filter_complex", ";".join(filters) + ";" + chain, "-map", "[out]",
              "-t", f"{seconds:.2f}", "-ar", "44100", "-ac", "1", "-b:a", "192k", str(output)])


def concat(files, output):
    """Re-encode once into a uniform 44.1kHz mono 192k MP3."""
    if not files:
        raise MediaError("没有可拼接的音频片段")
    lines = []
    for path in files:
        text = str(path).replace("'", "'\\''")
        lines.append(f"file '{text}'")
    listing = str(output) + ".concat.txt"
    with open(listing, "w", encoding="utf-8") as stream:
        stream.write("\n".join(lines) + "\n")
    run_args(["-f", "concat", "-safe", "0", "-i", listing,
              "-c:a", "libmp3lame", "-ar", "44100", "-ac", "1", "-b:a", "192k", str(output)],
             timeout=600)


class LocalMedia:
    """Bound adapter used by compose_audio so tests can inject a fake."""

    silence = staticmethod(silence)
    music = staticmethod(music)
    concat = staticmethod(concat)
