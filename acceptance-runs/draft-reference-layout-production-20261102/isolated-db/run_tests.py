"""Create only a named isolated test database; never modify the daily database."""
import os
from pathlib import Path
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from tools.local_runtime import load_dotenv
load_dotenv()
import psycopg
from psycopg.conninfo import make_conninfo
from psycopg import sql
name='zhijuan_layout_it_20261102'
base=os.environ['DATABASE_URL']
with psycopg.connect(base,autocommit=True) as conn:
    if not conn.execute('SELECT 1 FROM pg_database WHERE datname=%s',(name,)).fetchone():
        conn.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
isolated=make_conninfo(base,dbname=name)
with psycopg.connect(isolated,autocommit=True) as conn:
    for path in sorted(Path('database').glob('*.sql')):
        if int(path.name[:3])>=3:conn.execute(path.read_text())
env={k:v for k,v in os.environ.items() if k in {'PATH','HOME','TMPDIR','LANG','LC_ALL'}}
env.update(DATABASE_URL=isolated,ZHIJUAN_DRAFT_FIRST_TEST_DSN=isolated,ZHIJUAN_SKIP_DOTENV='1')
result=subprocess.run([sys.executable,'-m','pytest','tests/integration/test_draft_layout_postgres.py','-q'],env=env)
print('isolated_database',name,'test_exit',result.returncode)
raise SystemExit(result.returncode)
