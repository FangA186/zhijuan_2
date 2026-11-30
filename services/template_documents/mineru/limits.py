"""Bound aggregate parser memory, concurrent reads and time spent waiting for a slot."""

from contextlib import contextmanager
import fcntl
import os
import signal
import subprocess
import time


@contextmanager
def parser_slot(installation, deadline):
    with (installation / "parser.lock").open("a") as lock:
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise TimeoutError("MINERU_TIMEOUT")
                time.sleep(0.25)
        yield


def wait_for_parser(proc, deadline):
    try:
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("MINERU_TIMEOUT")
            try:
                return proc.wait(timeout=min(1, remaining))
            except subprocess.TimeoutExpired:
                stats = subprocess.run(
                    ["ps", "-axo", "pgid=,rss="], capture_output=True, text=True, timeout=3, check=True
                )
                kib = sum(
                    int(rss)
                    for group, rss in (line.split() for line in stats.stdout.splitlines())
                    if int(group) == proc.pid
                )
                if kib > 6 * 1024 * 1024:
                    raise RuntimeError("MINERU_MEMORY_LIMIT")
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
