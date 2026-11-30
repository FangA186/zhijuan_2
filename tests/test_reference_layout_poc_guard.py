"""Lightweight resource guard tests: no parsers, downloaded models or paid API."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.reference_layout_poc.resource_guard import GIB, run_guard


class GuardTests(unittest.TestCase):
    def guarded(self, script, **limits):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = run_guard([sys.executable, '-c', script], root / 'run',
                interval=.03, idle_seconds=3, available_floor=0,
                lock_path=root / 'serial.lock', **limits)
            self.assertTrue(result['release']['verified'], result)
            samples = [json.loads(line) for line in (root / 'run/samples.jsonl').read_text().splitlines()]
            self.assertTrue(samples)
            return result, samples

    def test_success_and_observe_only(self):
        result, samples = self.guarded('print("done")', observe=[os.getpid()])
        self.assertEqual(result['reason'], 'completed')
        self.assertEqual(result['returncode'], 0)
        self.assertTrue(samples[0]['observed'])
        os.kill(os.getpid(), 0)

    def test_failure(self):
        result, _ = self.guarded('raise SystemExit(7)')
        self.assertEqual((result['reason'], result['returncode']), ('child_failed', 7))

    def test_tree_limit_includes_grandchild(self):
        script = ('import subprocess,sys,time; '
                  'subprocess.Popen([sys.executable,"-c",'
                  '"import time; allocation=bytearray(40*1024*1024); time.sleep(20)"]); '
                  'time.sleep(20)')
        result, samples = self.guarded(script, rss_limit=45 * 1024 ** 2)
        self.assertEqual(result['reason'], 'tree_rss_limit')
        self.assertTrue(any(len(sample['processes']) >= 3 for sample in samples))

    def test_reparented_descendant_cleanup(self):
        script = ('import subprocess,sys; '
                  'subprocess.Popen([sys.executable,"-c","import time; time.sleep(20)"])')
        result, _ = self.guarded(script)
        self.assertEqual(result['reason'], 'completed')
        self.assertGreaterEqual(len(result['release']['stopped']), 2)

    def test_new_process_group_and_late_grandchild(self):
        script = ('import subprocess,sys,time; '
                  'subprocess.Popen([sys.executable,"-c",'
                  '"import subprocess,sys,time; time.sleep(.04); "'
                  '"subprocess.Popen([sys.executable,\\\"-c\\\",\\\"import time; time.sleep(20)\\\"]); "'
                  '"time.sleep(20)"],process_group=0); time.sleep(20)')
        with tempfile.TemporaryDirectory() as directory:
            result = run_guard([sys.executable, '-c', script], Path(directory) / 'run',
                idle_seconds=.3, available_floor=0, interval=.02,
                lock_path=Path(directory) / 'lock')
        self.assertEqual(result['reason'], 'no_page_progress')
        self.assertTrue(result['release']['verified'])
        self.assertGreaterEqual(len(result['release']['stopped']), 4)

    def test_page_idle_and_release(self):
        with tempfile.TemporaryDirectory() as directory:
            result = run_guard([sys.executable, '-c', 'import time; time.sleep(20)'],
                Path(directory) / 'run', idle_seconds=.12, available_floor=0,
                interval=.03, lock_path=Path(directory) / 'lock')
        self.assertEqual(result['reason'], 'no_page_progress')
        self.assertTrue(result['release']['verified'])

    def test_system_available_floor(self):
        with tempfile.TemporaryDirectory() as directory:
            result = run_guard([sys.executable, '-c', 'import time; time.sleep(20)'],
                Path(directory) / 'run', available_floor=100000 * GIB,
                interval=.03, lock_path=Path(directory) / 'lock')
        self.assertEqual(result['reason'], 'system_available_floor')
        self.assertTrue(result['release']['verified'])

    def test_low_memory_precheck_never_launches_parser(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch('tools.reference_layout_poc.resource_guard.subprocess.Popen') as launch:
                result = run_guard([sys.executable, '-c', 'pass'], root / 'run',
                    available_floor=100000 * GIB, lock_path=root / 'lock')
            launch.assert_not_called()
            self.assertEqual(result['status'], 'NOT_STARTED')
            self.assertEqual(result['peak_rss'], 0)

    def test_unavailable_initial_identity_fails_closed_and_cleans_session(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch('tools.reference_layout_poc.resource_guard.snapshot', return_value=None):
                with self.assertRaisesRegex(RuntimeError, 'supervisor identity'):
                    run_guard([sys.executable, '-c', 'import time; time.sleep(20)'],
                        root / 'run', available_floor=0, lock_path=root / 'lock')
            result = json.loads((root / 'run/result.json').read_text())
            self.assertEqual(result['reason'], 'monitor_error')
            self.assertTrue(result['release']['verified'])

    def test_serial_lock_rejects_second_parser(self):
        import fcntl
        with tempfile.TemporaryDirectory() as directory:
            lock = Path(directory) / 'lock'
            with lock.open('a') as held:
                fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
                with self.assertRaises(BlockingIOError):
                    run_guard([sys.executable, '-c', 'pass'], Path(directory) / 'run',
                              lock_path=lock)

    def test_progress_file_resets_idle_timer(self):
        with tempfile.TemporaryDirectory() as directory:
            progress = Path(directory) / 'progress'
            script = (f'from pathlib import Path; import time; p=Path({str(progress)!r}); '
                      '[(p.write_text(str(i)),time.sleep(.06)) for i in range(6)]')
            result = run_guard([sys.executable, '-c', script], Path(directory) / 'run',
                progress, idle_seconds=.2, available_floor=0, interval=.02,
                lock_path=Path(directory) / 'lock')
        self.assertEqual(result['reason'], 'completed')
        self.assertTrue(result['release']['verified'])


if __name__ == '__main__':
    unittest.main()
