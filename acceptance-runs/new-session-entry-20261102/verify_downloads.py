"""Verify actual browser downloads against current immutable artifact records."""
import hashlib
import json
import shutil
import sys
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.local_runtime import load_dotenv
load_dotenv()
from services.draft_first.repository import DraftRepository
from services.workbench.repository import WorkbenchRepository
from docx import Document
from pypdf import PdfReader

SID = '1c790b30-3ada-5f30-89aa-832de4976bea'
root = Path(__file__).resolve().parent
destination = root.parents[1] / 'deliverables/new-session-entry-20261102/final-layout-v2'
destination.mkdir(parents=True, exist_ok=True)
repo = DraftRepository()
paper = repo.paper(SID)
downloads = json.loads((root / 'browser-downloads-v2.json').read_text())
files = []
for download in downloads:
    identity = download['url'].rsplit('/', 1)[1]
    record = next(a for a in paper['artifacts'] if a['artifact_id'] == identity)
    raw = Path(download['path']).read_bytes()
    assert record['status'] == 'READY'
    assert hashlib.sha256(raw).hexdigest() == record['sha256']
    extension = 'pdf' if record['kind'].endswith('pdf') else 'docx'
    name = {'student': '学生试卷', 'answer_sheet': '答题卡', 'teacher_answers': '参考答案与评分标准'}[
        record['kind'].removesuffix('_' + extension)]
    target = destination / f'验收样卷_{name}.{extension}'
    shutil.copyfile(download['path'], target)
    pages = len(PdfReader(BytesIO(raw)).pages) if extension == 'pdf' else None
    if extension == 'docx':
        Document(BytesIO(raw))
    files.append({**record, 'path': str(target), 'pages': pages, 'browser_bytes_match': True})
assert len(files) == 6
with repo.psycopg.connect(repo.dsn) as conn:
    job_id = conn.execute('SELECT job_id FROM draft_first_artifacts WHERE artifact_id=%s',
                          (files[0]['artifact_id'],)).fetchone()[0]
    versions = conn.execute('SELECT kind,layout_revision,binding_revision FROM draft_first_artifacts '
                            'WHERE job_id=%s', (job_id,)).fetchall()
    conf = conn.execute("SELECT review_snapshot,dispositions FROM draft_first_confirmations "
                        "WHERE session_id=%s ORDER BY created_at", (SID,)).fetchall()
job = repo.jobs.get_by_job_id(job_id)
prior = repo.jobs.get_by_job_id('7671d95e-f954-4fa8-a376-6c0179c1ba8a')
assert job['teacher_source'] == prior['teacher_source']
previous = json.loads((root / 'FINAL-STATE.json').read_text())
assert paper['content'] == previous['content']
assert paper['scoring']['items'] == previous['scoring']['items']
summary = {'session_id': SID, 'job_id': job_id, 'files': files, 'artifact_versions': versions,
    'layout': paper['layout']['selected'], 'content_unchanged_by_layout_fix': True,
    'score_items_unchanged_by_layout_fix': True, 'teacher_answers_reused_identically': True,
    'latest_ai_review': paper['reviews'][0]['status'], 'confirmation_history': conf,
    'teaching_approval': 'NOT_SIGNED; software workflow acceptance sample only'}
(root / 'final-verification-v2.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2))
(root / 'FINAL-STATE-v2.json').write_text(json.dumps(paper, ensure_ascii=False, indent=2))
original = WorkbenchRepository().get('293cd7f0-639e-55cb-bf75-a14b8f6b95d0')
before = json.loads((root / 'user-session-before.json').read_text())
preserved = {key: original[key] == before[key] for key in ('files', 'messages')}
preserved.update({key: original['state'].get(key) == before['state'].get(key)
                 for key in ('structure', 'curriculum_selection')})
assert all(preserved.values())
(root / 'user-session-preserved.json').write_text(json.dumps(preserved, indent=2))
print({'job_id': job_id, 'files': [(a['kind'], a['pages']) for a in files],
       'layout': summary['layout'], 'original_user_materials_preserved': preserved})
