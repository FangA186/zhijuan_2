"""Repair this local proxy's missing mounts; preserve its ledger and old container."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import httpx
import psycopg
from psycopg.conninfo import conninfo_to_dict, make_conninfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from services.api import settings

def inspect(name):
    return json.loads(subprocess.check_output(['docker', 'inspect', name], text=True))[0]

def environment(container):
    return dict(entry.split('=', 1) for entry in container['Config']['Env'])

name = 'zhijuan-workflow-20260922-live-budget-proxy-1'
old = inspect(name)
assert old['Id'].startswith('468445c2f846')
assert not old['Config']['Labels'].get('com.docker.compose.project')
parameters = conninfo_to_dict(os.environ['DATABASE_URL'])
assert parameters['dbname'] == 'zhijuan_local' and parameters['host'] in ('localhost', '127.0.0.1')
for database in ('zhijuan_local', 'zhijuan_dev08_acceptance_20260930'):
    with psycopg.connect(make_conninfo(**dict(parameters, dbname=database))) as connection:
        assert not connection.execute("SELECT 1 FROM generation_jobs WHERE snapshot->>'status' IN ('QUEUED','RUNNING','PAUSED','RECONCILING') LIMIT 1").fetchone()

auth = environment(old)
entry = environment(inspect('zhijuan-workflow-20260922-live-solver-entry-1'))
author = environment(inspect('zhijuan-workflow-20260922-live-author-hermes-1'))
env = dict(os.environ)
env.update(DEEPSEEK_UPSTREAM_API_KEY=auth['DEEPSEEK_UPSTREAM_API_KEY'],
    ZHIJUAN_BUDGET_PROXY_TOKEN=auth['ZHIJUAN_BUDGET_PROXY_TOKEN'],
    HERMES_API_KEY=author['API_SERVER_KEY'], HERMES_SOLVER_API_KEY=entry['HERMES_SOLVER_API_KEY'],
    HERMES_SOLVER_UPSTREAM_KEY=entry['HERMES_SOLVER_UPSTREAM_KEY'], ZHIJUAN_RAW_API_DIR='')
override = ROOT / '.runtime/dev08-budget.override.yaml'
override.write_text('services:\n  budget-proxy:\n    image: ' + old['Image'] + '\n    environment:\n      ZHIJUAN_RAW_API_DIR: ""\n')
command = ['docker', 'compose', '--env-file', '/dev/null', '-p', 'zhijuan-workflow-20260922-live',
    '-f', str(ROOT / 'infra/workflow-acceptance/compose.yaml'),
    '-f', str(ROOT / 'infra/workflow-acceptance/compose.local-override.yaml'), '-f', str(override)]
check = subprocess.run([*command, 'config', '--quiet'], env=env, capture_output=True)
assert check.returncode == 0, 'Compose validation failed; existing service untouched'
subprocess.run(['docker', 'stop', '--time', '5', name], check=True, capture_output=True)
archived_name = name + '-pre-dev08-schema'
subprocess.run(['docker', 'rename', name, archived_name], check=True, capture_output=True)
up = subprocess.run([*command, 'up', '-d', '--no-deps', '--pull', 'never', 'budget-proxy'],
                    env=env, capture_output=True, timeout=60)
if up.returncode:
    raise RuntimeError('Proxy recreation failed; preserved previous container and ledger require inspection')
new = inspect(name)
assert new['Image'] == old['Image']
assert not environment(new).get('ZHIJUAN_RAW_API_DIR')
mounts = [mount['Destination'] for mount in new['Mounts']]
assert '/app/contracts/blueprint-design.schema.json' in mounts and '/app/live_budget_upstream.py' in mounts
with httpx.Client(trust_env=False, timeout=3) as client:
    headers = {'Authorization': 'Bearer ' + auth['ZHIJUAN_BUDGET_PROXY_TOKEN']}
    for attempt in range(20):
        try:
            response = client.get('http://127.0.0.1:8650/v1/models', headers=headers)
            if response.status_code == 200:
                break
        except httpx.HTTPError:
            pass
        time.sleep(.25)
    else:
        raise RuntimeError('New local proxy did not pass schema-aware readiness')
    budget = client.get('http://127.0.0.1:8650/internal/budget', headers=headers).json()
report = {'status': 'PASS', 'old_container_id': old['Id'], 'old_container_retained_as': archived_name,
    'new_container_id': new['Id'], 'image_id': new['Image'], 'mount_targets': mounts,
    'raw_response_capture_enabled': False, 'schema_aware_models_http': 200,
    'budget_calls': budget['calls'], 'historical_pending_count': budget['pending_count'],
    'ledger_replaced': False, 'model_calls': 0}
(ROOT / 'acceptance-runs/dev-08/generation/budget-runtime-rebuilt.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
