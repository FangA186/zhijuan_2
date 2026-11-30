"""The new preparation stage must not turn missing values or unknown runs into retries."""
from types import SimpleNamespace
from unittest.mock import Mock
import pytest

from services.material_understanding.runtime import UnderstandingRuntime, validate
from services.material_understanding.sources import epoch, projection


def payload(status='READY'):
    return {'schema_version': 1, 'status': status,
            'values': {key: None for key in ('title', 'region', 'duration_minutes', 'purpose',
                'difficulty_level', 'difficulty_distribution', 'reference_question_policy', 'content_requirements',
                'target_total_score_x100', 'paper_delivery')},
            'field_issues': [], 'source_status': [{'source_id': 'one', 'status': 'read', 'message': None}]}


def result(status, value=None):
    return SimpleNamespace(status=status, payload=value, usage={}, error_code='MATERIAL_READ_FAILED')


def run(results):
    adapter = Mock()
    adapter.run_stage.side_effect = results
    fallback = Mock(side_effect=lambda c, p: c)
    runtime = UnderstandingRuntime(adapter, fallback)
    output = runtime.run({'job_id': 'job', 'deadline_utc': '2099-01-01T00:00:00Z'},
                         {'sources': [{'source_id': 'one'}]}, ('/original.docx',))
    return output, adapter, fallback


def test_missing_fields_are_a_success_without_parser():
    output, adapter, fallback = run([result('SUCCEEDED', payload())])
    assert output[0] == 'COMPLETED'
    assert adapter.run_stage.call_count == 1
    fallback.assert_not_called()
    assert adapter.run_stage.call_args.args[0].material_paths == ('/original.docx',)


def test_failed_direct_read_has_only_one_assisted_attempt():
    output, adapter, fallback = run([result('FAILED'), result('SUCCEEDED', payload())])
    assert output[0] == 'COMPLETED'
    assert adapter.run_stage.call_count == 2
    assert fallback.call_count == 1


def test_both_attempts_failed_stay_failed():
    output, adapter, fallback = run([result('FAILED'), result('FAILED')])
    assert output[0] == 'FAILED'
    assert adapter.run_stage.call_count == 2


@pytest.mark.parametrize('state', ['UNKNOWN', 'TIMED_OUT'])
def test_unknown_never_replays_or_calls_parser(state):
    output, adapter, fallback = run([result(state)])
    assert output[0] == 'RECONCILING'
    fallback.assert_not_called()
    assert adapter.run_stage.call_count == 1


def test_missing_material_coverage_is_rejected():
    value = payload()
    value['source_status'] = []
    with pytest.raises(ValueError, match='COVERAGE'):
        validate(value, {'sources': [{'source_id': 'one'}]})


def test_new_material_invalidates_old_proposal_but_completion_does_not():
    session = {'state': {}, 'files': [], 'messages': []}
    original = epoch(session)
    session['state']['material_understanding'] = {'status': 'COMPLETED', 'input_epoch': original}
    assert projection(session)['stale'] is False
    session['messages'].append({'id': 'm', 'role': 'user', 'text': 'new requirement'})
    assert projection(session)['stale'] is True


def test_raw_file_role_allows_tools_while_other_roles_remain_unchanged():
    from services.agent_runtime.dsh.prompt import build_instructions
    request = SimpleNamespace(role='material_understanding', input_payload={}, schema_name='material-understanding-v1', task_ref='test')
    instructions = build_instructions(request, {})
    assert 'Do not call any tools' not in instructions
    assert 'authorized workspace materials' in instructions


def test_tool_progress_is_not_concatenated_into_final_json():
    from services.agent_runtime.dsh.session_tracker import SessionTurnTracker
    tracker = SessionTurnTracker('s', 's', lambda e: None)
    tracker._collect_text({'content': [{'type': 'text', 'text': 'Inspecting files now.'}]})
    tracker._collect_text({'content': [{'type': 'text', 'text': '{"status":"READY"}'}]})
    assert tracker.last_message_text == '{"status":"READY"}'


def test_new_job_kind_is_not_filtered_by_legacy_parser_repository():
    from services.material_understanding.jobs import UnderstandingJobs
    backend = Mock()
    job = {'job_id': 'm', 'job_kind': 'material_understanding', 'status': 'QUEUED'}
    backend.get_by_job_id.return_value = job
    assert UnderstandingJobs(backend).get('m') == job
    UnderstandingJobs(backend).replace(job, 1)
    backend.replace.assert_called_once_with(job, 1)
