"""One serial task thread leaves Celery's AMQP event loop free for broker heartbeats."""
from pathlib import Path
from tools.local_runtime_config import ROOT


def worker_command(root: Path = ROOT) -> list[str]:
    # --without-heartbeat suppresses Celery event broadcasts, not AMQP heartbeats.
    # Never disable broker heartbeats or late ACKs to mask a blocked consumer loop.
    return [str(root / '.venv/bin/celery'), '-A', 'services.worker.jobs:app', 'worker',
            '--pool=threads', '--concurrency=1', '--without-gossip',
            '--without-mingle', '--without-heartbeat', '--loglevel=INFO']
