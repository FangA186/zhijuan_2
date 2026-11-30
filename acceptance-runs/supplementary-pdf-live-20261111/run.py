"""One authorized call per PDF page, with durable no-replay receipts."""
import json
import os
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4
from tools.local_runtime import load_dotenv

load_dotenv()
from services.workbench.repository import WorkbenchRepository
from services.requirements.vision import manifest
from services.draft_first.runtime import DraftRuntime, next_request
from services.draft_first.material_readings import reading_request, accept_reading, ROLE
from services.template_search.storage import TemplateFileStore
from services.api.settings import settings

private = Path('.runtime/supplementary-pdf-live-20261111')
private.mkdir(mode=0o700, parents=True, exist_ok=True)
report = Path(__file__).parent

def save(path, value):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2))
    temporary.chmod(0o600)
    temporary.replace(path)

session = WorkbenchRepository().get('6770cf87-6f61-524b-94a3-393a3f6c0f76')
rows = [r for r in manifest(session, batch_pdf=True) if 'pdf_origin' in r]
assert [r['pdf_origin']['page'] for r in rows] == [1, 2, 3]
runtime = DraftRuntime()
job = {'job_id': 'pdf-live-' + str(uuid4()), 'attempts': [],
       'input': {'vision': rows, 'sources': []}}
for row in rows:
    number = row['pdf_origin']['page']
    path = private / f'page-{number}.json'
    if path.exists():
        existing = json.loads(path.read_text())
        assert existing['source_sha256'] == row['sha256']
        if existing.get('result', {}).get('status') != 'SUCCEEDED':
            raise RuntimeError('Prior dispatch requires reconciliation, not replay')
        continue
    image = private / f'page-{number}.png'
    image.write_bytes(TemplateFileStore().read(row['storage_key']))
    image.chmod(0o600)
    job['active_request'] = next_request(job, ROLE, reading_request(job, row))
    receipt = {'page': number, 'source_sha256': row['sha256'],
               'task_ref': job['active_request']['task_ref'], 'model': settings.deepseek_model_id,
               'engine': settings.agent_engine, 'dispatch_status': 'DISPATCHING'}
    save(path, receipt)
    print('DISPATCH', number, receipt['task_ref'], flush=True)
    result = runtime.run(job, None, None, lambda event: None, lambda: False)
    receipt.update(result=asdict(result), dispatch_status='RETURNED')
    save(path, receipt)
    summary = {k: receipt[k] for k in ('page', 'source_sha256', 'task_ref', 'model', 'engine')}
    summary.update(status=result.status, usage=dict(result.usage), error_code=result.error_code)
    save(report / f'page-{number}-receipt.json', summary)
    print('RETURN', number, result.status, dict(result.usage), result.error_code, flush=True)
    if result.status != 'SUCCEEDED':
        raise RuntimeError('Reading unsuccessful, retained result')
    job['material_readings'] = accept_reading(job, row, result.payload)
    job['attempts'].append({'task_ref': receipt['task_ref'], 'role': ROLE})
print('All three authorized pages returned', flush=True)
