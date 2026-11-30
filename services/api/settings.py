"""API Configuration and environment loading.

Adheres to AGENTS.md rules:
- Does not log or leak raw secrets.
- Loads runtime configuration from environment, .env and private .env.local.
"""
from __future__ import annotations
import os
from pathlib import Path
from pydantic import BaseModel, Field

def _load_env_file() -> None:
    from services.runtime_env import load_env_files
    root = Path(__file__).resolve().parents[2]
    load_env_files((root / '.env', root / '.env.local'))

_load_env_file()

class Settings(BaseModel):
    app_title: str = "知卷 AI 原创命题服务"
    app_version: str = "1.4.0"
    host: str = "127.0.0.1"
    port: int = 8000
    # Active agent engine. DeepSeek Harness is the default; `ZHIJUAN_AGENT_ENGINE=hermes`
    # is the explicit, reversible rollback switch (see DSH cutover runbook). Never a
    # silent fallback between engines.
    agent_engine: str = Field(default_factory=lambda: os.environ.get("ZHIJUAN_AGENT_ENGINE", "deepseek_harness").strip())
    dsh_bin: str = Field(default_factory=lambda: os.environ.get("ZHIJUAN_DSH_BIN", "").strip())
    dsh_base_url: str = Field(default_factory=lambda: os.environ.get("ZHIJUAN_DSH_BASE_URL", "").rstrip("/"))
    dsh_protocol: str = Field(default_factory=lambda: os.environ.get("ZHIJUAN_DSH_PROTOCOL", "deepseek-official").strip())
    dsh_api_key: str = Field(default_factory=lambda: os.environ.get("ZHIJUAN_DSH_API_KEY", "").strip())
    hermes_api_key: str = Field(default_factory=lambda: os.environ.get("HERMES_API_KEY", "").strip())
    hermes_api_base_url: str = Field(default_factory=lambda: os.environ.get("HERMES_API_BASE_URL", "").rstrip("/"))
    deepseek_model_id: str = Field(default_factory=lambda: os.environ.get("ZHIJUAN_GPT_MODEL_ID", "deepseek-flash").strip())
    deepseek_search_model_id: str = Field(default_factory=lambda: os.environ.get("ZHIJUAN_GPT_MODEL_ID", "deepseek-flash").strip())
    template_search_provider: str = Field(default_factory=lambda: os.environ.get("ZHIJUAN_TEMPLATE_SEARCH_PROVIDER", "deepseek_anthropic").strip())
    template_store_dir: str = Field(default_factory=lambda: os.environ.get("ZHIJUAN_TEMPLATE_STORE_DIR", "uploads/templates").strip())
    # Local generation runtime (contract C4). Same env keys are read elsewhere
    # via os.getenv; these defaults are the single source for the API layer.
    runtime_id: str = Field(default_factory=lambda: os.environ.get("ZHIJUAN_RUNTIME_ID", "zhijuan-local").strip())
    budget_internal_url: str = Field(default_factory=lambda: os.environ.get("ZHIJUAN_BUDGET_INTERNAL_URL", "http://127.0.0.1:8650/internal/budget").rstrip("/"))
    budget_proxy_token: str = Field(default_factory=lambda: os.environ.get("ZHIJUAN_BUDGET_PROXY_TOKEN", "").strip())
    heartbeat_ttl_seconds: float = Field(default_factory=lambda: float(os.environ.get("ZHIJUAN_HEARTBEAT_TTL_SECONDS", "20")))
    readiness_probe_timeout: float = Field(default_factory=lambda: float(os.environ.get("ZHIJUAN_READINESS_PROBE_TIMEOUT", "2.0")))
    readiness_cache_ttl: float = Field(default_factory=lambda: float(os.environ.get("ZHIJUAN_READINESS_CACHE_TTL", "3.0")))
    # Private-image guard rails for every vision call (structure parsing and requirements).
    # These are project limits, not provider-documented ones; tune them per deployment.
    vision_max_images: int = Field(default_factory=lambda: int(os.environ.get("ZHIJUAN_VISION_MAX_IMAGES", "12")))
    vision_max_bytes: int = Field(default_factory=lambda: int(os.environ.get("ZHIJUAN_VISION_MAX_BYTES", "6000000")))
    vision_max_pixels: int = Field(default_factory=lambda: int(os.environ.get("ZHIJUAN_VISION_MAX_PIXELS", "40000000")))
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "http://localhost:3002",
        "http://127.0.0.1:3002",
    ]

settings = Settings()
