"""Batch 1 tests for material understanding fault isolation and manual override."""
import json
from contextlib import contextmanager, ExitStack
from types import SimpleNamespace
from unittest.mock import Mock, patch
import pytest

from services.material_understanding.recovery import (
    isolated_parser_assist, is_partial_usable, normalize_understanding_payload,
)
from services.material_understanding.repository import UnderstandingRepository
from services.material_understanding.runtime import UnderstandingRuntime
from services.material_understanding.sources import collect, epoch
from services.workbench.repository import WorkbenchConflict
from tests.workbench_control_fixture import ControlFixture


def _payload(status='READY', source_status=None):
    return {
        'schema_version': 1,
        'status': status,
        'values': {'title': None, 'region': None},
        'field_issues': [],
        'source_status': source_status or [{'source_id': 'one', 'status': 'read', 'message': None}],
    }


def test_normalize_fills_nulls_and_strips_extra_keys():
    raw = {'status': 'READY', 'extra': 'ignored', 'values': {'title': '八年级月考', 'foo': 'bar'}}
    clean = normalize_understanding_payload(raw)
    assert set(clean) == {'schema_version', 'status', 'values', 'field_issues', 'source_status'}
    assert clean['values']['title'] == '八年级月考'
    assert clean['values']['region'] is None
    assert 'foo' not in clean['values']


def test_isolated_parser_assist_keeps_good_files_when_one_fails(tmp_path):
    good = tmp_path / 'good.pdf'
    bad = tmp_path / 'bad.txt'
    good.write_bytes(b'%PDF-1.4')
    bad.write_bytes(b'corrupt')

    @contextmanager
    def fake_reader(data, suffix, deadline):
        yield {'pages': [{'p': 1}]}, tmp_path

    ctx = isolated_parser_assist(
        {'sources': [{'source_id': 'f1', 'kind': 'file'}, {'source_id': 'f2', 'kind': 'file'}]},
        [str(good), str(bad)],
        read_document_fn=fake_reader,
    )
    assert len(ctx['parser_assistance']) == 2
    assert 'parsed' in ctx['parser_assistance'][0]
    assert ctx['parser_assistance'][1]['status'] == 'unreadable'

    with pytest.raises(ValueError, match='MATERIAL_FALLBACK_FORMAT_UNSUPPORTED'):
        isolated_parser_assist({'sources': [{'source_id': 'f2', 'kind': 'file'}]}, [str(bad)], fake_reader)


def test_runtime_returns_partial_on_assisted_attempt_when_one_source_read():
    partial = _payload('NEEDS_FALLBACK', [
        {'source_id': 'one', 'status': 'read', 'message': None},
        {'source_id': 'two', 'status': 'unreadable', 'message': '无法识别'},
    ])
    assert is_partial_usable(partial) is True
    adapter = Mock()
    adapter.run_stage.side_effect = [
        SimpleNamespace(status='FAILED', payload=None, usage={}, error_code='MATERIAL_READ_FAILED'),
        SimpleNamespace(status='SUCCEEDED', payload=partial, usage={}, error_code=None),
    ]
    runtime = UnderstandingRuntime(adapter, Mock(side_effect=lambda c, p: c))
    status, payload, error = runtime.run(
        {'job_id': 'j1', 'deadline_utc': '2099-01-01T00:00:00Z'},
        {'sources': [{'source_id': 'one', 'kind': 'file'}, {'source_id': 'two', 'kind': 'file'}]},
        ('/a.docx', '/b.png'),
    )
    assert status == 'PARTIAL'
    assert error is None
    assert payload['source_status'][1]['status'] == 'unreadable'


class ManualOverrideDBTests(ControlFixture):
    def test_manual_continue_unlocks_failed_session_and_ignores_bad_template(self):
        repo = UnderstandingRepository(self.jobs)
        bad_file = {'id': 'f-bad', 'kind': 'original', 'name': 'broken.docx', 'status': 'READY',
                    'template_id': 'tpl-bad', 'source_purpose': 'template'}
        with self.db.connect() as conn:
            conn.execute('INSERT INTO workbench_files(file_id,session_id,kind,file) VALUES (%s,%s,%s,%s::jsonb)',
                         ('f-bad', self.sid, 'original', json.dumps(bad_file)))
            state = {'material_reference_id': 'tpl-bad', 'task': {'id': self.jid, 'kind': 'material_understanding', 'status': 'FAILED'},
                     'material_understanding': {'id': self.jid, 'status': 'FAILED', 'values': {'title': '草稿'}, 'field_issues': [], 'source_status': []}}
            conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb WHERE session_id=%s',
                         (json.dumps(state), self.sid))
            conn.execute("UPDATE generation_jobs SET snapshot=jsonb_set(snapshot,'{status}','\"FAILED\"') WHERE snapshot->>'job_id'=%s",
                         (self.jid,))

        res = repo.manual_continue(self.sid, 1, 'k-manual', ignored_file_ids=['f-bad'])
        assert res['status'] == 'MANUAL_OVERRIDE'
        session = self.repo.get(self.sid)
        assert 'material_reference_id' not in session['state']
        assert session['state']['material_understanding']['status'] == 'MANUAL_OVERRIDE'
        assert session['state']['material_understanding']['values']['title'] == '草稿'
        context, paths, _ = collect(session)
        assert [s['source_id'] for s in context['sources']] == ['message:' + self.mid]
        assert paths == ()

    def test_manual_continue_refuses_active_job_and_prepare_accepts_manual_override(self):
        repo = UnderstandingRepository(self.jobs)
        with self.db.connect() as conn:
            conn.execute("UPDATE generation_jobs SET snapshot=jsonb_set(snapshot,'{status}','\"RECONCILING\"') WHERE snapshot->>'job_id'=%s",
                         (self.jid,))
        with pytest.raises(WorkbenchConflict):
            repo.manual_continue(self.sid, 1, 'k-busy')

        from services.material_understanding.draft_input import prepare
        curriculum = SimpleNamespace(repo=Mock())
        curriculum.repo.get_material_by_id.return_value = SimpleNamespace(id='book', is_visible=True, title='教材')
        curriculum.repo.get_chapter_tree.return_value = [{'id': 'c1', 'title': '第一单元'}]
        session = {'exam_id': 'exam', 'version': 2, 'files': [], 'messages': [],
                   'state': {'material_reference_id': 'tpl-1',
                             'material_understanding': {'status': 'MANUAL_OVERRIDE', 'ignored_file_ids': ['f-bad']}}}
        session['state']['material_understanding']['input_epoch'] = epoch(session)
        values = {'title': '手动设置卷', 'region': '成都市', 'duration_minutes': 60, 'purpose': 'practice',
                  'material_id': 'book', 'taught_scope': {'topics': ['c1']}, 'difficulty_level': 'medium'}
        with ExitStack() as mocks:
            mocks.enter_context(patch('services.material_understanding.draft_input.collect', return_value=({'sources': []}, (), 'ep')))
            mocks.enter_context(patch('services.material_understanding.draft_input._reference_docx', return_value=(b'not-a-zip', {'template_id': 'tpl-1'})))
            mocks.enter_context(patch('services.material_understanding.draft_input.source_state', return_value={}))
            mocks.enter_context(patch('services.workbench.duration_sources.validate_choice', return_value=None))
            frozen = prepare(session, values, curriculum)
        assert frozen['understanding_mode'] == 'manual_override'
        assert frozen['ignored_file_ids'] == ['f-bad']
        assert frozen['spec']['layout_preferences']['layout_status'] == 'UNSUPPORTED'
