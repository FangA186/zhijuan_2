"""Static local-runtime identifiers and inert dotenv parsing."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

ENV_PATH = ROOT / ".env"

# 只放不能出现在项目 .env 里的变量（如 DEEPSEEK_BASE_URL/DEEPSEEK_API_KEY：
# dsh 拒绝项目 .env 设置这些 bootstrap-only 名，会直接 exit 1）。
ENV_LOCAL_PATH = ROOT / ".env.local"

RUNTIME_DIR = ROOT / ".runtime"

PG_CONTAINER = "zhijuan-workflow-20260922-pg"

MQ_CONTAINER = "zhijuan-workflow-20260922-mq"

ALLOWED_CONTAINERS = (PG_CONTAINER, MQ_CONTAINER)

VHOST = "zhijuan-local"

GENERATION_TABLES = (
    "generation_exam_state",
    "generation_exam_revisions",
    "generation_jobs",
    "generation_job_outbox",
    "generation_job_results",
    "generation_job_history",
)

WORKER_MARKERS = ("services.worker.jobs", "services.worker.scheduler")

ACTIVE_JOB_STATUSES = ("QUEUED", "RUNNING", "PAUSED", "RECONCILING")

API_HEALTH_URL = "http://127.0.0.1:8000/health"

READY_URLS = ("http://127.0.0.1:8000/readyz", "http://127.0.0.1:8000/v1/readyz")

BROKER_HOST = "127.0.0.1"

BROKER_PORT = 55672

# Keep the existing tooling imports compatible while sharing API/worker semantics.
from services.runtime_env import parse_env_key_value, load_env_files


def load_dotenv(path: Path = ENV_PATH) -> dict[str, str]:
    """Load project files in order; a custom path never loads project private values."""
    paths = [path, ENV_LOCAL_PATH] if path == ENV_PATH else [path]
    return load_env_files(paths)
