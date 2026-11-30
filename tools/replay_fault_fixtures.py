"""Offline deterministic builders and stubs for cross-disciplinary fault replay."""
from contextlib import contextmanager
from copy import deepcopy
from io import BytesIO
import tempfile
from unittest.mock import patch

from docx import Document

from reference_code.adapter_contract import RunResult
from services.draft_first.validation import _PRIVATE_TEXT
from services.draft_first.worker import run_draft_job

_PRIVATE_KEYS = {'answer', 'teacher_answer', 'grading_rubric', 'solution', 'reference_answer'}


def contains_private_leak(value):
    """Return True if any dict key or public string exposes teacher-private material."""
    if isinstance(value, dict):
        return any(k in _PRIVATE_KEYS or contains_private_leak(v) for k, v in value.items())
    if isinstance(value, list):
        return any(contains_private_leak(v) for v in value)
    if isinstance(value, str):
        return bool(_PRIVATE_TEXT.search(value))
    return False


def make_node(node_id, kind, parent_id, order, text, **extra):
    return {
        'node_id': node_id, 'parent_id': parent_id, 'kind': kind, 'order': order,
        'number_label': extra.pop('number_label', None), 'text': text,
        'asset': extra.pop('asset', None), 'source_refs': extra.pop('source_refs', []), **extra,
    }


def make_paper(title, nodes, *, status='EDITABLE_DRAFT'):
    return {
        'schema_version': 1, 'mode': 'draft_first_v1', 'revision': 1,
        'title': title, 'status': status, 'completeness_issues': [], 'nodes': nodes,
    }


def make_gen_job(job_id, title, *, contract=None):
    return {
        'job_id': job_id, 'session_id': f'sid-{job_id}', 'job_kind': 'draft_generation',
        'version': 1, 'status': 'QUEUED', 'attempts': [], 'usage': {}, 'material_readings': {},
        'input': {
            'spec': {
                'title': title, 'layout_preferences': {'source': 'template'},
                **({'content_outline': {'reference_contract': contract}} if contract else {}),
            },
            'sources': [{'id': 'src1', 'kind': 'text', 'title': '教材节选', 'text': '示例素材'}],
            'catalogue': {}, 'structure': {'sections': [{'title': '第一部分', 'count': 2}]},
            'vision': [], 'reading_volumes': [],
        },
    }


class RecordingJobs:
    def __init__(self, snapshot):
        self.job = deepcopy(snapshot)

    def get_by_job_id(self, identifier):
        return deepcopy(self.job) if self.job.get('job_id') == identifier else None

    def replace(self, snapshot, version):
        if version != self.job['version']:
            raise RuntimeError('version conflict')
        self.job = {**deepcopy(snapshot), 'version': version + 1}
        return deepcopy(self.job)


class RecordingDrafts:
    def __init__(self, jobs):
        self.jobs = jobs
        self.saved_paper = None
        self.finished = None

    def complete_generation(self, job, paper, scoring_intent, drawings=()):
        self.saved_paper = deepcopy(paper)
        self.jobs.replace({**job, 'status': 'SUCCEEDED', 'result_status': paper['status']}, job['version'])

    def finish_job(self, job, status, error):
        self.finished = (status, error)
        self.jobs.replace({**job, 'status': status, 'error': error}, job['version'])


def run_worker_replay(job, outputs):
    """Run ``run_draft_job`` in an isolated temp dir capturing every runtime call."""
    jobs = RecordingJobs(job)
    drafts = RecordingDrafts(jobs)
    seen_calls = []
    idx = {'n': 0}

    class _Runtime:
        def run(self, current, *_args):
            i = idx['n']
            if i >= len(outputs):
                raise AssertionError('unexpected extra runtime call')
            idx['n'] += 1
            seen_calls.append(deepcopy(current['active_request']))
            return outputs[i]

    with tempfile.TemporaryDirectory() as tmpdir, \
         patch.dict('os.environ', {'ZHIJUAN_DRAFT_CANDIDATE_DIR': tmpdir}), \
         patch('services.draft_first.worker.DraftRepository', return_value=drafts):
        run_draft_job(job['job_id'], repository=jobs, runtime=_Runtime())
    return jobs.job, drafts, seen_calls


def make_reconcile_service(session_id, state, job_snapshot):
    """In-memory ControlRepository stub supporting reconcile_interrupt end-to-end."""
    db = {'jobs': {job_snapshot['job_id']: deepcopy(job_snapshot)}, 'sessions': {session_id: deepcopy(state)}}

    class _Result:
        def __init__(self, row):
            self._row = row

        def fetchone(self):
            return self._row

    class _Conn:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        @contextmanager
        def transaction(self):
            yield self

        def execute(self, sql, params=()):
            if 'FROM generation_jobs' in sql:
                return _Result((deepcopy(db['jobs'].get(params[0])),))
            if 'UPDATE generation_jobs' in sql:
                db['jobs'][params[1]] = deepcopy(eval_json(params[0]))
            elif 'FROM workbench_sessions' in sql:
                return _Result((deepcopy(db['sessions'].get(params[0])),))
            elif 'UPDATE workbench_sessions' in sql:
                db['sessions'][params[1]] = deepcopy(eval_json(params[0]))
            return _Result(None)

    def eval_json(raw):
        import json
        return json.loads(raw)

    class _Jobs:
        def get_by_job_id(self, jid):
            return deepcopy(db['jobs'].get(jid))

        def replace(self, snap, version):
            cur = db['jobs'][snap['job_id']]
            if cur['version'] != version:
                raise RuntimeError('conflict')
            db['jobs'][snap['job_id']] = {**deepcopy(snap), 'version': version + 1}
            return deepcopy(db['jobs'][snap['job_id']])

    class _Repo:
        dsn = 'memory://'
        psycopg = type('P', (), {'connect': staticmethod(lambda dsn: _Conn())})()
        jobs = _Jobs()

        def get(self, sid):
            return {'session_id': sid, 'state': deepcopy(db['sessions'][sid])}

    class _Service:
        repo = _Repo()

        def jobs(self, _conn, _data):
            return [deepcopy(j) for j in db['jobs'].values()]

    return _Service(), db


def nonstandard_music_template():
    """Return a non-standard school docx lacking numeric markers + compatible content."""
    doc = Document()
    doc.add_paragraph('2026年秋季学校校本音乐素养测评')
    doc.add_paragraph('四年级音乐')
    doc.add_paragraph('班级：        学号：        姓名：')
    doc.add_paragraph('板块A：旋律感知').runs[0].bold = True
    doc.add_paragraph('【曲目一】结合《茉莉花》旋律写出其拍号与情绪特征。')
    doc.add_paragraph('答：________________________________')
    doc.add_paragraph('【曲目二】简述合唱中声部均衡的重要性并举例说明。')
    doc.add_paragraph('答：________________________________')
    table = doc.add_table(rows=2, cols=8)
    table.cell(0, 0).text = ''
    buf = BytesIO()
    doc.save(buf)
    nodes = [
        make_node('s1', 'section', None, 0, '板块A：旋律感知'),
        make_node('q1', 'question', 's1', 0, '结合《采茶舞曲》写出拍号与速度特点。', number_label='1'),
        make_node('r1', 'answer_space', 'q1', 0, '答：________'),
        make_node('q2', 'question', 's1', 1, '结合校园合唱实践说明声部平衡要点。', number_label='2'),
        make_node('r2', 'answer_space', 'q2', 0, '答：________'),
    ]
    content = make_paper('2026年秋季校本音乐素养测评', nodes)
    spec = {'title': content['title'], 'grade': '四年级', 'subject': '音乐', 'content_scope': '校本乐理'}
    return buf.getvalue(), content, spec
