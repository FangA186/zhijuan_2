"""Multi-protocol routing for DeepSeek Harness (Anthropic, OpenAI Completions/Responses, Gemini)."""
from __future__ import annotations

import json
import os
from urllib.parse import urlparse

SUPPORTED_PROTOCOLS = (
    "deepseek-official",
    "anthropic-messages",
    "openai-completions",
    "openai-responses",
    "google-generative-ai",
)

_ALIASES = {
    "": "deepseek-official",
    "default": "deepseek-official",
    "deepseek": "deepseek-official",
    "deepseek-official": "deepseek-official",
    "anthropic": "deepseek-official",
    "anthropic-messages": "anthropic-messages",
    "claude": "anthropic-messages",
    "openai": "openai-completions",
    "openai-completions": "openai-completions",
    "chat-completions": "openai-completions",
    "openai-responses": "openai-responses",
    "responses": "openai-responses",
    "gemini": "google-generative-ai",
    "google": "google-generative-ai",
    "google-generative-ai": "google-generative-ai",
}

PI_AI_PROVIDER = "zhijuan-custom"


def normalize_protocol(raw: str | None) -> str:
    key = (raw or "").strip().lower()
    if key in _ALIASES:
        return _ALIASES[key]
    raise ValueError(
        f"不支持的 DSH 协议：{raw!r}；可选值：{', '.join(SUPPORTED_PROTOCOLS)}"
    )


def active_protocol() -> str:
    return normalize_protocol(os.getenv("ZHIJUAN_DSH_PROTOCOL", "deepseek-official"))


def uses_pi_ai(protocol: str) -> bool:
    return normalize_protocol(protocol) != "deepseek-official"


def dsh_provider_id(protocol: str) -> str:
    return PI_AI_PROVIDER if uses_pi_ai(protocol) else "deepseek-official"


def health_fields() -> dict[str, str]:
    proto = active_protocol()
    return {"provider": dsh_provider_id(proto), "protocol": proto}


def normalize_base_url(protocol: str, base_url: str | None) -> str:
    """Return the exact baseURL expected by DSH's SDK adapter for the given protocol."""
    proto = normalize_protocol(protocol)
    base = (base_url or "").strip().rstrip("/")
    if not base:
        defaults = {
            "deepseek-official": "https://api.deepseek.com/anthropic",
            "anthropic-messages": "https://api.anthropic.com",
            "openai-completions": "https://api.openai.com/v1",
            "openai-responses": "https://api.openai.com/v1",
            "google-generative-ai": "https://generativelanguage.googleapis.com/v1beta",
        }
        return defaults[proto]
    path = urlparse(base).path.rstrip("/")
    if proto in {"openai-completions", "openai-responses"}:
        return base if path.endswith("/v1") else f"{base}/v1"
    if proto == "google-generative-ai":
        if path.endswith("/v1beta") or path.endswith("/v1"):
            return base
        return f"{base}/v1beta"
    if proto == "anthropic-messages":
        return base[:-3] if path.endswith("/v1") else base
    return base


def _image_enabled() -> bool:
    return (os.environ.get("ZHIJUAN_MODEL_SUPPORTS_IMAGE") or "1").strip().lower() not in {"0", "false", "no", "off"}


def pi_ai_patch_rows(protocol: str, model_id: str | None, base_url: str | None) -> list[str]:
    """Emit cordis.patch.yml row activating llm-pi-ai for non-default protocols."""
    proto = normalize_protocol(protocol)
    if not uses_pi_ai(proto):
        return []
    target = (model_id or "").strip() or "deepseek-flash"
    modalities = ["text", "image"] if _image_enabled() else ["text"]
    resolved_base = normalize_base_url(proto, base_url)
    provider_cfg = {
        PI_AI_PROVIDER: {
            "apiKeyEnv": "DEEPSEEK_API_KEY",
            "displayName": f"Zhijuan ({proto})",
            "api": proto,
            "baseURL": resolved_base,
            "defaultContextWindow": 1048576,
            "defaultMaxTokens": 65536,
            "defaultInput": modalities,
            "models": [
                {
                    "id": target,
                    "name": target,
                    "contextWindow": 1048576,
                    "maxTokens": 65536,
                    "input": modalities,
                }
            ],
        }
    }
    return [
        "- id: llm-pi-ai\n  config:\n    providers: " + json.dumps(provider_cfg, ensure_ascii=False),
    ]
