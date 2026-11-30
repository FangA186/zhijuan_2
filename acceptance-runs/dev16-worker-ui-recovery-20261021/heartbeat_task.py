"""Isolated non-business Celery fixture: only bounded sleep and audit metadata."""
import json
import os
import time
from pathlib import Path
from celery import Celery
from kombu import Exchange, Queue

QUEUE = os.environ['DEV16_TEST_QUEUE']
DIRECTORY = Path(os.environ['DEV16_TEST_DIRECTORY'])
app = Celery('dev16-heartbeat', broker=os.environ['CELERY_BROKER_URL'])
app.conf.update(task_queues=(Queue(QUEUE, Exchange(QUEUE), routing_key=QUEUE, durable=True),),
    task_default_queue=QUEUE, task_default_exchange=QUEUE, task_default_routing_key=QUEUE,
    task_create_missing_queues=False, task_acks_late=True, worker_prefetch_multiplier=1,
    broker_heartbeat=4, broker_heartbeat_checkrate=2,
    worker_enable_remote_control=False, task_ignore_result=True,
    broker_connection_retry_on_startup=True)


@app.task(name='dev16.sleep', bind=True)
def slow(self):
    path = DIRECTORY / 'events.jsonl'
    with path.open('a') as stream:
        stream.write(json.dumps({'event': 'start', 'task_id': self.request.id,
            'redelivered': bool(self.request.delivery_info.get('redelivered')),
            'at': time.monotonic()}) + '\n')
    time.sleep(14)
    with path.open('a') as stream:
        stream.write(json.dumps({'event': 'done', 'task_id': self.request.id,
                                 'at': time.monotonic()}) + '\n')
