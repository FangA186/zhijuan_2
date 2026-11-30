"""Assemble one teacher listening MP3 from structured scripts.

Network calls and ffmpeg execution are injected so offline tests can prove the
event contract (reading counts, pauses, narration overrides) without audio tools.
"""
from __future__ import annotations

from pathlib import Path

from .events import TooManyEvents, build_events, speaking_seconds_estimate
from .narration import default_closing, default_opening


class ComposeError(RuntimeError):
    """The script cannot be rendered into audio under the current contract."""


def _ext(index):
    return f"{index:04d}.mp3"


def compose_audio(parts, *, options, narration, meta, read_config, workdir, synth, media):
    """Render events to segments and concatenate them; returns (bytes, report)."""
    from services.exam.listening_policy import is_structured_script
    usable = [part for part in parts or [] if is_structured_script(part.get("script"))]
    if not usable:
        raise ComposeError("没有可合成的结构化听力朗读稿")
    legacy = [part for part in parts or [] if not is_structured_script(part.get("script"))]
    if legacy:
        raise ComposeError("存在旧版纯文本听力稿，需重新生成结构化听力稿后再合成")
    defaults = {"opening": default_opening, "closing": default_closing}
    try:
        events = build_events(parts, options=options, narration=narration, meta=meta,
                              read_config=read_config, defaults=defaults)
    except TooManyEvents as exc:
        raise ComposeError(str(exc)) from exc
    directory = Path(workdir)
    directory.mkdir(parents=True, exist_ok=True)
    files = []
    speech = 0
    for index, event in enumerate(events):
        path = str(directory / _ext(index))
        if event["kind"] == "speech":
            if event.get("genre") and hasattr(synth, "options"):
                synth(event["speaker"], event["text"], path, genre=event["genre"])
            else:
                synth(event["speaker"], event["text"], path)
            speech += 1
        elif event["kind"] == "silence":
            media.silence(float(event["seconds"]), path)
        else:
            media.music(path, float(event.get("seconds") or 16))
        files.append(path)
    output = str(directory / "listening.mp3")
    media.concat(files, output)
    data = Path(output).read_bytes()
    if len(data) < 1024:
        raise ComposeError("合成音频为空或过短")
    report = {"events": len(events), "speech_segments": speech,
              "silence_segments": sum(1 for event in events if event["kind"] == "silence"),
              "music_segments": sum(1 for event in events if event["kind"] == "music"),
              "estimated_seconds": round(speaking_seconds_estimate(events)),
              "bytes": len(data)}
    return data, report
