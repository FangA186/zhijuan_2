"""Replace only the idle local proxy, preserving its config and read-only rootfs.

Configuration is forwarded locally in memory; credentials are neither printed
nor written to evidence. The stopped previous container is retained for rollback.
"""
import http.client
import json
import socket
import sqlite3
import subprocess
from pathlib import Path
from urllib.parse import quote
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository

NAME='zhijuan-workflow-20260922-live-budget-proxy-1'
NEW=NAME+'-schema-stages-20261024'
OLD=NAME+'-before-schema-stages-20261024'
ROOT=Path(__file__).resolve().parents[2]
repo=PostgresJobRepository()
with repo.psycopg.connect(repo.dsn) as db:
    assert db.execute("select count(*) from generation_jobs where snapshot->>'status' in ('RUNNING','QUEUED','PAUSED')").fetchone()[0]==0
with sqlite3.connect('file:/tmp/zhijuan-workflow-20260922/budget/acceptance.sqlite?mode=ro',uri=True) as db:
    assert db.execute("select count(*) from reservations where status='RESERVED'").fetchone()[0]==0
context=json.loads(subprocess.check_output(['docker','context','inspect']))[0]
endpoint=context['Endpoints']['docker']['Host']
assert endpoint.startswith('unix://')
class Docker(http.client.HTTPConnection):
    def connect(self):
        self.sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        self.sock.connect(endpoint[7:])

def call(method,path,body=None):
    connection=Docker('localhost',timeout=40)
    connection.request(method,path,body=None if body is None else json.dumps(body),
                       headers={'Content-Type':'application/json'})
    response=connection.getresponse();data=response.read();status=response.status
    connection.close()
    if status>=300:raise RuntimeError(f'Docker {method} failed: HTTP {status}')
    return json.loads(data) if data else None

old=call('GET',f'/containers/{NAME}/json')
assert old['Name']=='/'+NAME and old['HostConfig']['ReadonlyRootfs'] is True
config=old['Config'].copy();config['Image']=old['Image']
config.pop('Hostname',None)
host=old['HostConfig'].copy()
for name in ['strict_schema_compile.py','strict_schema_conditions.py']:
    host.setdefault('Binds',[]).append(f'{ROOT}/tools/{name}:/app/{name}:ro')
networks={name:{'Aliases':[alias for alias in info.get('Aliases') or []
                          if alias!=old['Id'][:12] and alias!=old['Id']]}
          for name,info in old['NetworkSettings']['Networks'].items()}
created=call('POST','/containers/create?name='+quote(NEW),
             {**config,'HostConfig':host,'NetworkingConfig':{'EndpointsConfig':networks}})
call('POST',f'/containers/{NAME}/stop?t=20')
try:
    call('POST',f'/containers/{NAME}/rename?name='+quote(OLD))
    call('POST',f'/containers/{NEW}/rename?name='+quote(NAME))
    call('POST',f'/containers/{NAME}/start')
except Exception:
    call('POST',f'/containers/{OLD}/start')
    raise
metadata={'container':NAME,'new_id':created['Id'],'previous_id':old['Id'],
          'rollback_container':OLD,'image':old['Image'],'readonly_rootfs':host['ReadonlyRootfs'],
          'added_readonly_modules':['strict_schema_compile.py','strict_schema_conditions.py']}
Path(__file__).with_name('proxy-deployment.json').write_text(json.dumps(metadata,indent=2))
print(json.dumps(metadata))
