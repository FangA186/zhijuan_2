"""Direct local worker entrypoint; production uses the Celery CLI."""


def run_worker():
    from services.worker.jobs import app, _start_worker_heartbeat, _stop_worker_heartbeat

    _start_worker_heartbeat()
    try:
        app.worker_main()
    finally:
        _stop_worker_heartbeat()
