"""Guarded local POC operations with live read-only service observation."""
import contextlib
import json
import os
from pathlib import Path

import psutil

from tools.reference_layout_poc.poc_paths import PADDLE_PYTHON, POC, render_env
from tools.reference_layout_poc.resource_guard import run_guard


def service_pids():
    pids = []
    for process in psutil.process_iter(['pid', 'cmdline']):
        command = ' '.join(process.info.get('cmdline') or [])
        if ('services.api.main:app' in command or 'services.worker' in command) and process.pid != os.getpid():
            pids.append(process.pid)
    return pids


@contextlib.contextmanager
def environment(values):
    before = {key: os.environ.get(key) for key in values}
    os.environ.update(values)
    try:
        yield
    finally:
        for key, value in before.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def guarded(command, output, progress=None, env=None):
    values = {'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1',
              'VECLIB_MAXIMUM_THREADS': '1', 'MKL_NUM_THREADS': '1',
              'PADDLE_PDX_MODEL_SOURCE': 'bos'}
    values.update(render_env())
    values.update(env or {})
    with environment(values):
        result = run_guard(list(map(str, command)), output, progress, observe=service_pids())
    print(json.dumps({'guard': str(output), 'reason': result['reason'],
                      'status': result.get('status'), 'peak_rss': result['peak_rss'],
                      'released': result['release']['verified']}), flush=True)
    if not result['release']['verified']:
        raise RuntimeError('Owned parser session not fully released; do not start another stage')
    return result


def module(python, name, *args):
    return [str(python), '-m', f'tools.reference_layout_poc.{name}', *map(str, args)]


def render_exports(source, output):
    progress = Path(output).with_name(Path(output).name + '-progress')
    return guarded(module(PADDLE_PYTHON, 'render_outputs', '--input-root', source,
        '--output-root', output, '--progress-file', progress),
        Path(output).with_name(Path(output).name + '-guard'), progress)
