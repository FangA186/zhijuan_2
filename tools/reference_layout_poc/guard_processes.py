"""Identity checked process sampling; only the newly created session is stopped."""
import os
import signal
import time

import psutil


def snapshot(process):
    try:
        with process.oneshot():
            return {'pid': process.pid, 'created': process.create_time(),
                    'rss': process.memory_info().rss, 'status': process.status()}
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return None


def session_members(leader):
    """Session membership also finds grandchildren reparented after parent exit."""
    members = []
    for process in psutil.process_iter():
        try:
            if os.getsid(process.pid) == leader:
                item = snapshot(process)
                if item:
                    members.append(item)
        except (ProcessLookupError, PermissionError):
            pass
    return members


def alive(item):
    try:
        process = psutil.Process(item['pid'])
        return (process.create_time() == item['created'] and
                process.status() != psutil.STATUS_ZOMBIE)
    except psutil.NoSuchProcess:
        return False


def stop_session(child, identity):
    """Freeze before discovery: a fork cannot race the subsequent kill sweep.

    The supervisor stays alive until this call, anchoring ownership of its session.
    No caller-supplied PID, service process, or stale saved PID is signalled.
    """
    if child.poll() is not None or (identity is not None and not alive(identity)):
        return {'verified': False, 'remaining': [], 'error': 'supervisor_exited'}
    if os.getsid(child.pid) != child.pid:
        return {'verified': False, 'remaining': [], 'error': 'session_mismatch'}
    # An unreaped Popen child anchors the PID even if its first psutil read failed.
    os.killpg(child.pid, signal.SIGSTOP)
    # Descendants can create their own process groups within this session.
    frozen = set()
    while True:
        members = session_members(child.pid)
        fresh = [item for item in members if (item['pid'], item['created']) not in frozen]
        if not fresh:
            break
        for item in fresh:
            try:
                process = psutil.Process(item['pid'])
                if process.create_time() == item['created']:
                    process.send_signal(signal.SIGSTOP)
            except psutil.NoSuchProcess:
                pass
            frozen.add((item['pid'], item['created']))
    # A controlled parser must not escape the private session (daemonize/setsid).
    for item in members:
        if item['pid'] != child.pid and alive(item):
            try:
                process = psutil.Process(item['pid'])
                if process.create_time() == item['created']:
                    process.kill()
            except psutil.NoSuchProcess:
                pass
    os.killpg(child.pid, signal.SIGKILL)
    child.wait(timeout=10)
    deadline = time.monotonic() + 5
    remaining = [item for item in members if alive(item)]
    while remaining and time.monotonic() < deadline:
        time.sleep(.05)
        remaining = [item for item in remaining if alive(item)]
    return {'verified': not remaining, 'remaining': remaining,
            'stopped': members, 'available_after': psutil.virtual_memory().available}
