"""Real RabbitMQ probe; unique QA queues only, never import production jobs."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import uuid
from kombu import Connection

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.local_runtime_config import load_dotenv
load_dotenv()
BROKER = os.environ['CELERY_BROKER_URL']
HERE = Path(__file__).resolve().parent
reports = []

for pool in ('solo', 'threads'):
    name = 'dev16-heartbeat-' + pool + '-' + uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix='dev16-heartbeat-') as directory:
        env = {k: os.environ[k] for k in ['PATH', 'HOME', 'LANG', 'TMPDIR'] if k in os.environ}
        env.update(CELERY_BROKER_URL=BROKER, DEV16_TEST_QUEUE=name,
                   DEV16_TEST_DIRECTORY=directory, PYTHONPATH=str(HERE),
                   ZHIJUAN_SKIP_DOTENV='1')
        log = Path(directory) / 'worker.log'
        with log.open('wb') as output:
            worker = subprocess.Popen([str(ROOT/'.venv/bin/celery'), '-A', 'heartbeat_task:app',
                'worker', '--pool='+pool, '--concurrency=1', '-Q', name,
                '--without-gossip', '--without-mingle', '--without-heartbeat', '--loglevel=INFO',
                '--hostname='+name+'@%h'], env=env, cwd=ROOT,
                stdout=output, stderr=subprocess.STDOUT)
        samples = []
        try:
            # A producer connection declares only this exact QA queue/exchange.
            with Connection(BROKER) as connection:
                channel = connection.channel()
                from kombu import Exchange, Queue
                queue = Queue(name, Exchange(name), routing_key=name, durable=True)(channel)
                queue.declare()
                deadline = time.monotonic()+20
                while time.monotonic()<deadline:
                    state = queue.queue_declare(passive=True)
                    if state.consumer_count:
                        break
                    if worker.poll() is not None:
                        raise RuntimeError('isolated worker exited before ready')
                    time.sleep(.2)
                else:
                    raise RuntimeError('isolated worker not ready')
                # Publish one Celery protocol task without importing business code.
                from celery import Celery
                producer = Celery('dev16-producer', broker=BROKER)
                task = producer.send_task('dev16.sleep', queue=name, exchange=name, routing_key=name)
                started = time.monotonic()
                while time.monotonic()-started < 22:
                    state = queue.queue_declare(passive=True)
                    samples.append({'elapsed': round(time.monotonic()-started, 2),
                                    'consumer_count': state.consumer_count,
                                    'ready': state.message_count})
                    time.sleep(1)
                path = Path(directory)/'events.jsonl'
                events = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
                text = log.read_text(errors='replace')
                reports.append({'pool': pool, 'queue': name, 'broker_heartbeat_seconds':4,
                    'sleep_seconds':14, 'published_tasks':1,
                    'execution_starts':sum(e['event']=='start' for e in events),
                    'execution_completions':sum(e['event']=='done' for e in events),
                    'redelivered_starts':sum(e.get('redelivered',False) for e in events),
                    'connection_loss_observed':'Connection to broker lost' in text,
                    'same_task_ids':all(e['task_id']==task.id for e in events),
                    'samples':samples})
                producer.close()
        finally:
            worker.terminate()
            try: worker.wait(timeout=20)
            except subprocess.TimeoutExpired:
                worker.kill();worker.wait(timeout=5)
            with Connection(BROKER) as connection:
                connection.channel().queue_delete(name)
                connection.channel().exchange_delete(name)
            # Raw worker logs remain only in this destroyed temporary directory.
    (HERE/'heartbeat-probe.json').write_text(json.dumps(reports,indent=2))
    print(json.dumps({k:v for k,v in reports[-1].items() if k!='samples'}),flush=True)
