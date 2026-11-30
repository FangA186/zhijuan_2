"""DEV-08 isolated acceptance. *-live modes require the recorded user authorization."""
import os
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from services.api import settings  # Application loader; credentials are never printed.
import psycopg
from psycopg.conninfo import conninfo_to_dict, make_conninfo

DATABASE = 'zhijuan_dev08_acceptance_20260930'
params = conninfo_to_dict(os.environ['DATABASE_URL'])
assert params.get('host') in ('127.0.0.1', 'localhost')
assert params.get('dbname') == 'zhijuan_local'
params['dbname'] = DATABASE
dsn = make_conninfo(**params)
command = sys.argv[1] if len(sys.argv) > 1 else 'api'
vhost = 'dev08-acceptance-20260930'

if command == 'queue-init':
    broker = urlsplit(os.environ['CELERY_BROKER_URL'])
    assert broker.hostname in ('127.0.0.1', 'localhost')
    for args in (['add_vhost', vhost],
                 ['set_permissions', '-p', vhost, broker.username, '.*', '.*', '.*']):
        result = subprocess.run(['docker', 'exec', 'zhijuan-workflow-20260922-mq',
                                 'rabbitmqctl', *args], capture_output=True)
        if result.returncode:
            raise SystemExit('Dedicated acceptance vhost setup failed')
    print('Dedicated acceptance vhost ready:', vhost)
    raise SystemExit(0)

if command == 'migrate':
    with psycopg.connect(dsn) as conn:
        assert conn.execute('SELECT current_database()').fetchone()[0] == DATABASE
        for name in sys.argv[2:]:
            path = ROOT / 'database' / name
            assert path.parent == ROOT / 'database' and path.suffix == '.sql'
            conn.execute(path.read_text())
            print('Applied to isolated database:', name)
elif command in {'api', 'api-live', 'worker-live', 'scheduler-live'}:
    env = {k: os.environ[k] for k in ('PATH', 'HOME', 'LANG', 'TMPDIR') if k in os.environ}
    if command.endswith('-live'):
        broker = urlsplit(os.environ['CELERY_BROKER_URL'])
        assert broker.hostname in ('127.0.0.1', 'localhost')
        env['CELERY_BROKER_URL'] = urlunsplit(broker._replace(path='/' + vhost))
        keys = ('HERMES_API_BASE_URL', 'HERMES_API_KEY',
                'HERMES_SOLVER_API_BASE_URL', 'HERMES_SOLVER_API_KEY',
                'DEEPSEEK_API_KEY', 'ZHIJUAN_DEEPSEEK_MODEL_ID',
                'ZHIJUAN_BUDGET_INTERNAL_URL', 'ZHIJUAN_BUDGET_PROXY_TOKEN')
        env.update({key: os.environ[key] for key in keys if key in os.environ})
        parser_configuration = ROOT / '.runtime/dev08-template-parser.json'
        if parser_configuration.is_file():
            parser_values = json.loads(parser_configuration.read_text())
            for key in ('HERMES_TEMPLATE_PARSER_API_BASE_URL', 'HERMES_TEMPLATE_PARSER_API_KEY',
                        'ZHIJUAN_PDFTOTEXT_PATH', 'ZHIJUAN_TEMPLATE_PARSER_MODEL_ID'):
                if parser_values.get(key):
                    env[key] = parser_values[key]
        env.update(ZHIJUAN_TEMPLATE_SEARCH_PROVIDER='deepseek_anthropic',
                   ZHIJUAN_DEEPSEEK_SEARCH_MODEL_ID='deepseek-flash',
                   ZHIJUAN_TEMPLATE_LEASE_DIR=str(ROOT / '.runtime/dev08-search-leases'))
    env.update(DATABASE_URL=dsn, ZHIJUAN_SKIP_DOTENV='1',
               ZHIJUAN_RUNTIME_ID='dev08-isolated-acceptance',
               ZHIJUAN_TEMPLATE_DNS_MODE='cloudflare',
               ZHIJUAN_TEMPLATE_STORE_DIR=str(ROOT / 'acceptance-runs/dev-08/runtime-data'))
    os.chdir(ROOT)
    python = str(ROOT / '.venv/bin/python')
    if command == 'worker-live':
        args = ['-m', 'celery', '-A', 'services.worker.jobs:app', 'worker',
                '--pool=solo', '--concurrency=1', '--without-gossip', '--without-mingle',
                '--without-heartbeat', '--loglevel=WARNING', '--hostname=dev08@%h']
    elif command == 'scheduler-live':
        args = ['-m', 'services.worker.scheduler']
    else:
        args = ['-m', 'uvicorn', 'services.api.main:app', '--host', '127.0.0.1', '--port', '8018', '--no-access-log']
    os.execve(python, [python, *args], env)
else:
    raise SystemExit('Expected migrate, queue-init, api, api-live, worker-live, scheduler-live')
