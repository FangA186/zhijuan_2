"""A hard deadline also covers SDK initialization, prompt admission and shutdown."""
import threading
import time
from .client import DshJsonRpcClient, DshRuntimeError


class BoundedDshClient(DshJsonRpcClient):
    def __init__(self, *args, deadline, **kwargs):
        super().__init__(*args, **kwargs)
        self.restricted_workspace = True
        self.deadline = deadline
        self._deadline_timer = None

    def start(self):
        if self.deadline <= time.time():
            raise DshRuntimeError('deadline expired before SDK launch')
        super().start()
        self._deadline_timer = threading.Timer(max(0, self.deadline - time.time()), self._kill)
        self._deadline_timer.daemon = True
        self._deadline_timer.start()

    def _request(self, method, params, timeout):
        remaining = self.deadline - time.time()
        if remaining <= 0:
            self._kill()
            raise DshRuntimeError('SDK deadline expired')
        return super()._request(method, params, min(timeout, remaining))

    def _kill(self):
        self._closed = True
        if self._proc and self._proc.poll() is None:
            self._proc.kill()

    def shutdown(self, timeout=0.1):
        proxy = getattr(self, "provider_proxy", None)
        if proxy:
            proxy.close()
        if self._deadline_timer:
            self._deadline_timer.cancel()
        self._kill()
        proc = self._proc
        if proc:
            try:
                proc.wait(timeout=0.1)
            except Exception:
                pass
            for stream in (proc.stdin, proc.stdout, proc.stderr):
                if stream:
                    try:
                        stream.close()
                    except OSError:
                        pass
