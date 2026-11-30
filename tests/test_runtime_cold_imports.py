"""Cold runtime entrypoints in isolated processes; no broker, DB or model operations."""
import os
from pathlib import Path
import subprocess
import sys
import unittest


class RuntimeColdImportTests(unittest.TestCase):
    def run_cold(self, args):
        env = {key: os.environ[key] for key in ('PATH', 'HOME', 'LANG', 'TMPDIR') if key in os.environ}
        # CLI --help/import only; port 1 is deliberately unreachable and no consumer is started.
        env.update(ZHIJUAN_SKIP_DOTENV='1', CELERY_BROKER_URL='amqp://127.0.0.1:1//')
        result = subprocess.run([sys.executable, *args], cwd=Path(__file__).resolve().parents[1],
                                env=env, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_api_entrypoint_imports_in_fresh_process(self):
        self.run_cold(['-c', 'from services.api.main import app; assert app is not None'])

    def test_worker_entrypoint_imports_in_fresh_process(self):
        self.run_cold(['-c', 'from services.worker.jobs import app; assert app is not None'])

    def test_repository_imports_before_exam_package_in_fresh_process(self):
        self.run_cold(['-c', 'from services.api.repositories import PostgresJobRepository; '
                      'assert PostgresJobRepository is not None'])

    def test_scheduler_first_tick_imports_worker_with_injected_noop_operations(self):
        self.run_cold(['-c', 'from services.worker.scheduler import _tick; '
                      'assert _tick(dispatch=lambda: 0, reconcile=lambda: 0) == (0, 0)'])

    def test_celery_cli_resolves_application_before_worker_help(self):
        output = self.run_cold(['-m', 'celery', '-A', 'services.worker.jobs:app', 'worker', '--help'])
        self.assertIn('Usage:', output)
