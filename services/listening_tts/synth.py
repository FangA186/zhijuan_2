"""Edge-TTS synthesis with a content-addressed per-segment cache.

Edge-TTS is a networked Microsoft voice service; it is only called when a teacher
explicitly requests audio. Every segment is cached by (voice, rate, text) so retries
reuse finished work and a failure never publishes a partial file.
"""
from __future__ import annotations

import asyncio
import hashlib
import os
import shutil
from pathlib import Path

from .audio import MediaError, run_args
from .options import rate_for, voice_for

ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = ROOT / ".runtime" / "listening-tts-cache"
MIN_SEGMENT_BYTES = 1024


class TtsUnavailable(RuntimeError):
    """edge-tts is not installed in this environment."""


class TtsFailed(RuntimeError):
    """A segment could not be synthesized; the caller must not publish partial audio."""


def cache_key(voice, rate, text):
    return hashlib.sha256(f"{voice}|{rate}|{text}".encode("utf-8")).hexdigest()


async def _save(text, voice, rate, raw_path):
    import edge_tts
    task = edge_tts.Communicate(text=text, voice=voice, rate=rate, volume="+0%", pitch="+0Hz")
    await task.save(str(raw_path))


def normalize_segment(raw_path, cached_path):
    run_args(["-i", str(raw_path), "-af", "loudnorm=I=-16:TP=-1.5:LRA=7",
              "-ar", "44100", "-ac", "1", "-c:a", "libmp3lame", "-b:a", "192k", str(cached_path)])
    if not Path(cached_path).exists() or Path(cached_path).stat().st_size < MIN_SEGMENT_BYTES:
        raise TtsFailed("语音片段为空或损坏")


def synthesize(speaker, text, output, *, options=None, cache_dir=None, rate_override=None, genre=None):
    """Synthesize one segment to `output`, using the persistent cache."""
    voice = voice_for(options, speaker)
    rate = rate_override or rate_for(options, speaker, genre=genre)
    directory = Path(cache_dir or CACHE_DIR)
    directory.mkdir(parents=True, exist_ok=True)
    cached = directory / f"{cache_key(voice, rate, text)}.mp3"
    if not cached.exists() or cached.stat().st_size < MIN_SEGMENT_BYTES:
        raw = str(cached) + ".raw.mp3"
        try:
            asyncio.run(_save(text, voice, rate, raw))
        except ImportError as exc:
            raise TtsUnavailable("未安装 edge-tts，无法合成听力音频") from exc
        except Exception as exc:
            raise TtsFailed("Edge-TTS 合成失败：" + str(exc)[:300]) from exc
        try:
            normalize_segment(raw, cached)
        except MediaError as exc:
            raise TtsFailed(str(exc)) from exc
        finally:
            if os.path.exists(raw):
                os.remove(raw)
    shutil.copy2(cached, output)
    return {"voice": voice, "rate": rate}


class EdgeSynth:
    """Bound adapter so compose tests can inject a fake network-free synth."""

    def __init__(self, options=None, cache_dir=None):
        self.options = options
        self.cache_dir = cache_dir

    def __call__(self, speaker, text, output, *, rate_override=None, genre=None):
        return synthesize(speaker, text, output, options=self.options,
                          cache_dir=self.cache_dir, rate_override=rate_override, genre=genre)
