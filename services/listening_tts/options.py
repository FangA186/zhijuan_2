"""Teacher-selectable listening-audio render options.

Options describe how already-generated text becomes audio (voice, speed, trial flow);
they never change the paper, its questions or the frozen specification revision.
"""
from __future__ import annotations

import re

SPEAKERS = ("NARRATOR", "FEMALE", "MALE")
RATE_SPEAKERS = ("NARRATOR", "FEMALE", "MALE", "PASSAGE")
_RATE_RE = re.compile(r"^([+-]?)(\d{1,2})%$")

DEFAULT_VOICES = {
    "NARRATOR": "zh-CN-XiaoxiaoNeural",
    "FEMALE": "en-US-JennyNeural",
    "MALE": "en-US-GuyNeural",
}

# Only audited Edge-TTS voices may be requested; a model never supplies these.
ALLOWED_VOICES = {
    "NARRATOR": ("zh-CN-XiaoxiaoNeural", "zh-CN-YunxiNeural", "zh-CN-YunyangNeural", "zh-CN-XiaoyiNeural"),
    "FEMALE": ("en-US-JennyNeural", "en-GB-SoniaNeural", "en-US-AriaNeural", "en-US-MichelleNeural"),
    "MALE": ("en-US-GuyNeural", "en-GB-RyanNeural", "en-US-DavisNeural", "en-GB-ThomasNeural"),
}

RATE_PROFILES = {
    "slow_clear": {"NARRATOR": "-12%", "FEMALE": "-20%", "MALE": "-20%", "PASSAGE": "-23%"},
    "slow": {"NARRATOR": "-18%", "FEMALE": "-15%", "MALE": "-17%", "PASSAGE": "-18%"},
    "normal": {"NARRATOR": "-10%", "FEMALE": "-8%", "MALE": "-10%", "PASSAGE": "-12%"},
    "fast": {"NARRATOR": "-2%", "FEMALE": "+2%", "MALE": "0%", "PASSAGE": "0%"},
}
DEFAULT_RATE_PROFILE = "normal"
ALLOWED_KEYS = {"rate_profile", "voices", "rates", "include_trial_dialog", "item_first_repeat"}


class InvalidOptions(ValueError):
    """Teacher-supplied render options violate the server-owned allowlist."""


def _normalize_rate(value):
    if not isinstance(value, str):
        raise InvalidOptions("语速百分比格式无效")
    match = _RATE_RE.match(value.strip())
    if not match:
        raise InvalidOptions("语速须为百分比格式，如 -20% 或 +5%")
    sign, digits = match.group(1) or "+", int(match.group(2))
    signed = -digits if sign == "-" else digits
    if not -50 <= signed <= 30:
        raise InvalidOptions("语速范围须在 -50% 到 +30% 之间")
    return f"{signed:+d}%" if signed != 0 else "+0%"


def normalize_options(value):
    if value is None:
        value = {}
    if not isinstance(value, dict) or set(value) - ALLOWED_KEYS:
        raise InvalidOptions("听力音频设置包含未知字段")
    profile = value.get("rate_profile", DEFAULT_RATE_PROFILE)
    if profile not in RATE_PROFILES:
        raise InvalidOptions("不支持的语速档位")
    voices = dict(DEFAULT_VOICES)
    supplied = value.get("voices") or {}
    if not isinstance(supplied, dict) or set(supplied) - set(SPEAKERS):
        raise InvalidOptions("音色设置包含未知说话人")
    for speaker, voice in supplied.items():
        if voice not in ALLOWED_VOICES[speaker]:
            raise InvalidOptions("不支持的音色")
        voices[speaker] = voice
    rates = {}
    supplied_rates = value.get("rates") or {}
    if not isinstance(supplied_rates, dict) or set(supplied_rates) - set(RATE_SPEAKERS):
        raise InvalidOptions("自定义语速包含未知说话人")
    for speaker, rate in supplied_rates.items():
        if rate is not None and str(rate).strip() != "":
            rates[speaker] = _normalize_rate(rate)
    include_trial = bool(value.get("include_trial_dialog", False))
    item_first = bool(value.get("item_first_repeat", False))
    result = {"rate_profile": profile, "voices": voices}
    if rates:
        result["rates"] = rates
    if include_trial:
        result["include_trial_dialog"] = True
    if item_first:
        result["item_first_repeat"] = True
    return result


def voice_for(options, speaker):
    return (options or {}).get("voices", DEFAULT_VOICES).get(speaker, DEFAULT_VOICES["NARRATOR"])


def rate_for(options, speaker, *, genre=None):
    opts = options or {}
    custom = opts.get("rates") or {}
    if genre == "passage" and speaker in {"FEMALE", "MALE"} and "PASSAGE" in custom:
        return custom["PASSAGE"]
    if speaker in custom:
        return custom[speaker]
    profile = opts.get("rate_profile", DEFAULT_RATE_PROFILE)
    table = RATE_PROFILES.get(profile, RATE_PROFILES[DEFAULT_RATE_PROFILE])
    if genre == "passage" and speaker in {"FEMALE", "MALE"} and "PASSAGE" in table:
        return table["PASSAGE"]
    return table.get(speaker, table["NARRATOR"])


def identity(options):
    """Stable option identity for cache keys and idempotency."""
    normalized = normalize_options(options)
    out = {
        "rate_profile": normalized["rate_profile"],
        "voices": {speaker: normalized["voices"][speaker] for speaker in SPEAKERS},
    }
    if normalized.get("rates"):
        out["rates"] = {k: normalized["rates"][k] for k in sorted(normalized["rates"])}
    if normalized.get("include_trial_dialog"):
        out["include_trial_dialog"] = True
    if normalized.get("item_first_repeat"):
        out["item_first_repeat"] = True
    return out
