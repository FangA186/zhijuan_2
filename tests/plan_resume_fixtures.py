"""Synthetic completed planner fixture, no provider/network/DB."""
import copy
from unittest.mock import Mock
from services.api.store_state import ExamStoreState
from services.workbench.plan_resume_guard import digest


def fixture():
    reference = {'template_id': 'template', 'template_version': 1, 'structure_version': 2,
                 'confirmation_id': 'confirmation', 'target_region': {'province': 'synthetic'}}
    spec = {'generation_mode': 'student_only', 'confirmed_template': reference}
    plan = {'plan_id': 'plan', 'exam_id': 's', 'spec_revision': 1, 'plan_revision': 1, 'revision': 1,
        'canonical_spec': spec, 'slots': [{'slot_id': 'one', 'question_type': 'short_answer'}],
        'template_snapshot': {'confirmed_template': reference}, 'confirmed': True}
    plan['plan_hash'] = ExamStoreState._plan_hash(plan)
    planning = {'job_id': 'planning-job', 'job_kind': 'planning', 'target_exam_id': 's',
        'status': 'COMPLETED', 'version': 5, 'spec_revision': 1, 'generation_mode': 'student_only',
        'spec_snapshot': spec, 'result': copy.deepcopy(plan), 'skeleton': {'canonical_spec': spec}}
    workflow = {'stage': 'blocked', 'plan_id': planning['job_id'], 'spec_revision': 1,
        'authorized_spec_revision': 1, 'generation_mode': 'student_only', 'confirmed_template': reference}
    session = {'session_id': 's', 'exam_id': 's', 'version': 8, 'state': {
        'workflow': workflow, 'task': {'id': 'planning-job'}, 'structure': {'template_id': 'template', 'version': 2}}}
    draft = {'spec': spec, 'spec_revision': 1, 'blueprint': plan, 'template_selection': reference}
    source = ('source-revision', {'complete': True, 'errors': [], 'assets': [{'role': 'original', 'sha256': 'a'*64}]})
    layout = {'mode': 'native', 'source_sha256': 'a'*64}
    job = {'job_id': 'generation', 'exam_id': 's', 'spec_revision': 1, 'status': 'QUEUED',
        'version': 1, 'generation_mode': 'student_only', 'spec_snapshot': spec, 'plan_snapshot': plan,
        'reference_layout_snapshot': layout, 'workbench_session_id': 's',
        'plan_resume_authorization': {'request_key': 'key', 'request_hash': 'digest',
            'plan_job_id': 'planning-job', 'layout_mode': 'native'}}
    return session, draft, planning, source, job


def repository(session, draft, planning, source, existing=None, *, raced=False):
    conn = Mock()
    conn.__enter__ = Mock(return_value=conn)
    conn.__exit__ = Mock(return_value=False)
    conn.transaction.return_value = Mock(__enter__=Mock(), __exit__=Mock(return_value=False))
    calls = []
    reference = draft['spec']['confirmed_template']
    def execute(sql, args=None):
        calls.append((sql, args))
        cursor = Mock(rowcount=1)
        if 'SELECT version,snapshot,exam_id' in sql:
            cursor.fetchone.return_value = (99 if raced else session['version'], session['state'], session['exam_id'])
        elif 'SELECT state FROM generation_exam_state' in sql:
            cursor.fetchone.return_value = (draft,)
        elif 'SELECT spec_revision FROM generation_exam_revisions' in sql:
            cursor.fetchone.return_value = (draft['spec_revision'],)
        elif "snapshot->>'template_id'" in sql:
            cursor.fetchall.return_value = []
        elif 'SELECT snapshot FROM generation_jobs' in sql:
            cursor.fetchone.return_value = ((planning,) if args[0].startswith('planning:') else
                                           ((existing,) if existing else None))
        elif 'SELECT source_revision,source_bundle' in sql:
            cursor.fetchone.return_value = source
        elif 'SELECT current_version FROM exam_templates' in sql:
            cursor.fetchone.return_value = (reference['template_version'],)
        elif 'SELECT template_id,template_version,structure_version,target_region' in sql:
            cursor.fetchone.return_value = tuple(reference[k] for k in
                ('template_id', 'template_version', 'structure_version', 'target_region'))
        return cursor
    conn.execute.side_effect = execute
    repo = Mock(dsn='fake')
    repo.psycopg.connect.return_value = conn
    return repo, calls
