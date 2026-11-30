"""Wait on the authoritative turn/end event, not a potentially open session."""
import time
from .client import DshRuntimeError


def wait_turn(client, tracker, request, cancelled, deadline, interval):
    while tracker.finish_reason is None:
        try: stopping = cancelled()
        except Exception as exc: raise DshRuntimeError('cancellation state unknown') from exc
        if stopping:
            if hasattr(client, 'terminate'): client.terminate()
            return
        if time.time() >= deadline:
            if hasattr(client, 'terminate'): client.terminate()
            raise DshRuntimeError('turn deadline reached; original result requires reconciliation')
        proc = getattr(client, '_proc', None)
        if proc is not None and proc.poll() is not None:
            raise DshRuntimeError('process exited without turn terminal')
        time.sleep(interval)
