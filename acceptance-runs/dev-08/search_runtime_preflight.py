"""Native container/MCP startup probe; does not submit any model run."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from services.api import settings
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from services.template_search.container_runtime import start
from services.template_search.container_lease import load, docker

params = conninfo_to_dict(os.environ['DATABASE_URL'])
assert params['dbname'] == 'zhijuan_local' and params['host'] in ('localhost', '127.0.0.1')
params['dbname'] = 'zhijuan_dev08_acceptance_20260930'
os.environ.update(DATABASE_URL=make_conninfo(**params), ZHIJUAN_SKIP_DOTENV='1',
    ZHIJUAN_TEMPLATE_LEASE_DIR=str(ROOT / '.runtime/dev08-search-leases'),
    ZHIJUAN_TEMPLATE_DNS_MODE='cloudflare', ZHIJUAN_DEEPSEEK_SEARCH_MODEL_ID='deepseek-flash')
job_id = str(uuid4())
report = {'job_id': job_id, 'started_at': datetime.now(timezone.utc).isoformat(),
          'no_model_run_requested': True, 'status': 'FAIL'}
try:
    lease = start(job_id)
    report.update(status='PASS', verified_mcp_tools=lease.verified_mcp_tools,
                  verified_builtin_tools=lease.verified_builtin_tools,
                  container_id=lease.container_id, base_url=lease.base_url)
except Exception as error:
    report['error_type'] = type(error).__name__
    report['error'] = str(error) if isinstance(error, RuntimeError) else 'preflight failed'
finally:
    lease = load(job_id)
    if lease:
        lease.release()
        report['released'] = True
    target = Path(sys.argv[1])
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(report, ensure_ascii=False))
raise SystemExit(0 if report['status'] == 'PASS' else 1)
