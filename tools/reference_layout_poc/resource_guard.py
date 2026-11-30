"""Serial local parser guard. Run with a Python environment containing psutil.

Progress is an explicit file updated after a completed page/stage, never log noise.
Parsers must keep descendants in the private session (no daemonization/setsid).
"""
import argparse
import fcntl
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import psutil

from tools.reference_layout_poc.guard_processes import session_members, snapshot, stop_session

GIB = 1024 ** 3


def run_guard(command, output, progress=None, *, rss_limit=6 * GIB,
              available_floor=6 * GIB, idle_seconds=600, interval=1,
              observe=(), lock_path=None):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    lock_path = lock_path or Path(__file__).resolve().parents[2] / '.runtime/four-library-poc/parser.lock'
    Path(lock_path).parent.mkdir(parents=True, exist_ok=True)
    with open(lock_path, 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return _run(command, output, progress, rss_limit, available_floor,
                    idle_seconds, interval, observe)


def _run(command, output, progress, rss_limit, available_floor, idle, interval, observe):
    status = output / 'child-status.json'
    if status.exists() or (output / 'result.json').exists():
        raise ValueError('Use a fresh evidence directory')
    available_before = psutil.virtual_memory().available
    if available_before < available_floor:
        result = {'reason': 'system_available_floor', 'status': 'NOT_STARTED',
                  'returncode': None, 'peak_rss': 0, 'seconds': 0,
                  'available_before': available_before,
                  'limits': {'rss': rss_limit, 'available': available_floor, 'idle': idle},
                  'release': {'verified': True, 'remaining': [], 'stopped': [],
                              'available_after': available_before}}
        (output / 'result.json').write_text(json.dumps(result, indent=2))
        return result
    start = last_progress = time.monotonic()
    previous_progress = None
    reason, returncode, peak = 'monitor_error', None, 0
    observed = [snapshot(psutil.Process(pid)) for pid in observe]
    observed = [item for item in observed if item]
    signals = []
    handlers = {}
    child = identity = None
    release = {'verified': False}
    try:
        for signum in (signal.SIGINT, signal.SIGTERM):
            handlers[signum] = signal.signal(signum, lambda sig, frame: signals.append(sig))
        with (output / 'parser.log').open('wb') as log, (output / 'samples.jsonl').open('w') as samples:
            supervisor = Path(__file__).with_name('guard_supervisor.py')
            child = subprocess.Popen([sys.executable, str(supervisor), str(status), *command],
                                     start_new_session=True, stdout=log, stderr=subprocess.STDOUT)
            identity = snapshot(psutil.Process(child.pid))
            if identity is None:
                raise RuntimeError('Could not establish owned supervisor identity')
            while True:
                now = time.monotonic()
                members = session_members(child.pid)
                rss = sum(item['rss'] for item in members)
                peak = max(peak, rss)
                available = psutil.virtual_memory().available
                services = []
                for item in observed:
                    try:
                        current = snapshot(psutil.Process(item['pid']))
                        if current and current['created'] == item['created']:
                            services.append(current)
                    except psutil.NoSuchProcess:
                        pass
                samples.write(json.dumps({'seconds': now-start, 'rss': rss,
                    'available': available, 'processes': members, 'observed': services}) + '\n')
                samples.flush()
                if progress and Path(progress).exists():
                    stat = Path(progress).stat()
                    marker = (stat.st_mtime_ns, stat.st_size)
                    if marker != previous_progress:
                        previous_progress, last_progress = marker, now
                if signals:
                    reason = f'signal_{signals[0]}'
                elif rss > rss_limit:
                    reason = 'tree_rss_limit'
                elif available < available_floor:
                    reason = 'system_available_floor'
                elif now - last_progress > idle:
                    reason = 'no_page_progress'
                elif status.exists():
                    returncode = json.loads(status.read_text())['returncode']
                    reason = 'completed' if returncode == 0 else 'child_failed'
                elif child.poll() is not None:
                    reason = 'supervisor_exited'
                else:
                    time.sleep(interval)
                    continue
                break
    finally:
        if child is not None:
            release = stop_session(child, identity)
        for signum, handler in handlers.items():
            signal.signal(signum, handler)
        result = {'reason': reason, 'returncode': returncode, 'peak_rss': peak,
                  'seconds': time.monotonic()-start, 'release': release,
                  'limits': {'rss': rss_limit, 'available': available_floor, 'idle': idle}}
        (output / 'result.json').write_text(json.dumps(result, indent=2))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--progress-file')
    parser.add_argument('--observe-pid', type=int, action='append', default=[])
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if not command:
        parser.error('A parser command is required')
    result = run_guard(command, args.output, args.progress_file, observe=args.observe_pid)
    print(json.dumps(result, indent=2))
    return 0 if result['reason'] == 'completed' and result['release']['verified'] else 1


if __name__ == '__main__':
    sys.exit(main())
