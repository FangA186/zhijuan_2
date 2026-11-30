"""Both local launch paths keep serial business work off the AMQP event loop."""
import os
from pathlib import Path
import unittest
from unittest.mock import Mock, patch
from tools.local_worker_command import worker_command
from tools.local_runtime_generation import start_generation


class WorkerCommandTests(unittest.TestCase):
    def test_command_keeps_single_task_and_never_disables_amqp_heartbeat(self):
        command = worker_command(Path('/qa'))
        self.assertEqual(command[:4], ['/qa/.venv/bin/celery', '-A', 'services.worker.jobs:app', 'worker'])
        self.assertIn('--pool=threads', command)
        self.assertIn('--concurrency=1', command)
        self.assertNotIn('--pool=solo', command)
        self.assertFalse(any('broker-heartbeat' in flag for flag in command))
        self.assertIn('--without-heartbeat', command)  # Event broadcasts only.

    def test_regular_runtime_passes_shared_command_to_actual_spawn_hook(self):
        hooks = Mock()
        hooks.api_health.return_value = True, 'healthy'
        hooks.container_state.return_value = 'running', 'up'
        hooks.database_check.return_value = True, 'ready', None
        hooks._ensure_vhost.return_value = True, 'ready'
        hooks._read_pid_file.return_value = None
        hooks._readiness_snapshot.return_value = {'ok': True}
        worker, scheduler = Mock(), Mock()
        worker.poll.return_value = scheduler.poll.return_value = None
        worker.pid, scheduler.pid = 101, 102
        hooks.spawn_process.side_effect = [worker, scheduler]
        with patch.dict(os.environ, {'CELERY_BROKER_URL': 'amqp://test.invalid'}):
            self.assertTrue(start_generation(hooks)['ok'])
        self.assertEqual(hooks.spawn_process.call_args_list[0].args, (worker_command(), 'worker'))

    def test_launchd_entry_execs_same_command_without_spawning_or_loading_keys(self):
        from tools.local_generation_service import main
        with patch('tools.local_generation_service.load_dotenv'), \
             patch('tools.local_generation_service._write_pid_file') as pid, \
             patch('os.execv', side_effect=RuntimeError('captured')) as execute:
            with self.assertRaisesRegex(RuntimeError, 'captured'):
                main('worker')
        self.assertEqual(execute.call_args.args, (worker_command()[0], worker_command()))
        pid.assert_called_once()

    def test_application_ack_and_prefetch_contract_stays_unchanged(self):
        from services.worker.jobs import celery_app
        with patch.dict(os.environ, {'CELERY_BROKER_URL': 'amqp://test.invalid'}):
            app = celery_app()
        self.assertTrue(app.conf.task_acks_late)
        self.assertEqual(app.conf.worker_prefetch_multiplier, 1)
        self.assertNotEqual(app.conf.broker_heartbeat, 0)
        app.close()
