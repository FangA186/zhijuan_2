"""Check cancellation from outside the guard without changing this test's handlers."""
import json
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path


class GuardSignalTests(unittest.TestCase):
    def test_sigterm_cleans_owned_processes_and_persists_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'run'
            script = ('from tools.reference_layout_poc.resource_guard import run_guard; '
                      f'import sys; r=run_guard([sys.executable,\"-c\",'
                      f'\"import time; time.sleep(30)\"],{str(output)!r},available_floor=0); '
                      'sys.exit(1 if r[\"reason\"] != \"completed\" else 0)')
            command = [sys.executable, '-c', script]
            process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                deadline = time.monotonic() + 5
                samples = output / 'samples.jsonl'
                while not (samples.exists() and samples.stat().st_size):
                    if process.poll() is not None or time.monotonic() > deadline:
                        self.fail('Guard did not start sampling')
                    time.sleep(.02)
                process.send_signal(signal.SIGTERM)
                process.communicate(timeout=10)
                self.assertEqual(process.returncode, 1)
                result = json.loads((output / 'result.json').read_text())
                self.assertEqual(result['reason'], f'signal_{signal.SIGTERM}')
                self.assertTrue(result['release']['verified'])
            finally:
                if process.poll() is None:
                    process.kill()
                    process.communicate(timeout=10)


if __name__ == '__main__':
    unittest.main()
