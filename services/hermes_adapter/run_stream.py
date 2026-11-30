"""Read native Hermes SSE; only publish explicit output and safe event fields."""
import json
import os
import queue
import re
import threading

import httpx


def safe_text(value):
    from services.agent_runtime.validation.text import safe_text as _shared
    return _shared(value)


_SECRET_KEY = re.compile(r'(?i)(authorization|api[_-]?key|token|password|cookie|secret|credential)')


def debug_raw_event(raw):
    """Temporary local debug capture; only with ZHIJUAN_DEBUG_RAW_EVENTS=1.

    Never used for products, checks or exports: sanitized, bounded and kept in the
    local job activity only so a teacher can inspect the raw gateway events.
    """
    if os.getenv('ZHIJUAN_DEBUG_RAW_EVENTS') != '1':
        return None
    def clean(value, depth=0):
        if depth > 6:
            return '[truncated]'
        if isinstance(value, str):
            return safe_text(value)[:2000]
        if value is None or isinstance(value, (int, float, bool)):
            return value
        if isinstance(value, dict):
            return {str(key)[:80]: ('[hidden]' if _SECRET_KEY.search(str(key)) else clean(item, depth + 1))
                    for key, item in list(value.items())[:40]}
        if isinstance(value, list):
            return [clean(item, depth + 1) for item in value[:40]]
        return safe_text(str(value))[:200]
    return {'event': 'debug.raw', 'raw': clean(raw)}


def public_event(raw):
    """No reasoning.available, headers, tool arguments, or arbitrary result objects."""
    kind = raw.get('event')
    fields = {
        'message.delta': ('delta',), 'message.interim': ('text',),
        'tool.started': ('tool',), 'tool.completed': ('tool', 'duration', 'error'),
        'run.started': (), 'run.completed': (), 'run.failed': ('error',),
        'run.cancelled': (), 'run.interrupted': ('error',),
    }
    if kind not in fields:
        return None
    return {'event': kind, **{k: safe_text(raw[k]) if isinstance(raw[k], str) else raw[k]
                            for k in fields[kind] if k in raw and isinstance(raw[k], (str, int, float, bool))}}


class RunStream:
    def __init__(self, adapter, request, emit):
        self.adapter, self.request, self.emit = adapter, request, emit
        self.events = queue.Queue(maxsize=1024)
        self.stop = threading.Event()
        self.thread = None
        self.response = None
        self.run_id = None
        self.error = None
        self.saw_delta = False
        self.debug_count = 0

    def start(self, run_id):
        self.run_id = run_id
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()

    def read(self):
        try:
            with self.adapter.client.stream('GET', self.adapter.base_url + f'/v1/runs/{self.run_id}/events',
                    headers={'Authorization': f'Bearer {self.adapter.api_key}'}, timeout=30) as response:
                self.response = response
                response.raise_for_status()
                if 'text/event-stream' not in response.headers.get('content-type', ''):
                    raise ValueError('NOT_SSE')
                data = []
                for line in response.iter_lines():
                    if self.stop.is_set():
                        return
                    if line.startswith('data:'):
                        data.append(line[5:].lstrip())
                    elif not line and data:
                        raw = json.loads('\n'.join(data))
                        data = []
                        if raw.get('run_id') != self.run_id:
                            raise ValueError('RUN_ID_MISMATCH')
                        event = public_event(raw)
                        debug = debug_raw_event(raw) if self.debug_count < int(
                            os.getenv('ZHIJUAN_DEBUG_RAW_EVENT_LIMIT', '120')) else None
                        if debug:
                            self.debug_count += 1
                            try: self.events.put(debug, timeout=.2)
                            except queue.Full: pass
                        if event:
                            while not self.stop.is_set():
                                try:
                                    self.events.put(event, timeout=.2)
                                    break
                                except queue.Full:
                                    continue
        except (httpx.HTTPError, ValueError, TypeError):
            self.error = '实时事件连接中断或不可用；继续查询原调用，最终输出将单独显示。'

    def drain(self):
        batch = []
        while True:
            try:
                item = self.events.get_nowait()
            except queue.Empty:
                break
            if item['event'] == 'message.delta' and batch and batch[-1]['event'] == 'message.delta':
                batch[-1]['delta'] += item.get('delta', '')
            else:
                batch.append(item)
        for item in batch:
            self.saw_delta |= item['event'] == 'message.delta'
            self.emit({'event': 'activity', 'task_ref': self.request.task_ref,
                       'run_id': self.run_id, 'data': item})
        if self.error:
            message, self.error = self.error, None
            self.emit({'event': 'activity', 'task_ref': self.request.task_ref,
                       'data': {'event': 'stream.unavailable', 'text': message}})

    def close(self):
        self.stop.set()
        if self.response is not None:
            self.response.close()
        if self.thread:
            self.thread.join(timeout=2.5)


class TransportInfo:
    def health(self):
        return {"agent_framework": "hermes", "gateway_configured": bool(self.base_url and self.api_key)}

    def capabilities(self):
        return {"native_runs": True, "native_events": True, "tested_tool_isolation": False, "tested_json_output": False}


def terminal_failure(state, usage):
    from services.agent_runtime.validation.terminal import terminal_failure as _shared
    return _shared(state, usage)
