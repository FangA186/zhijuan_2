"""Validate public-only edits and invalidate files belonging to older question revisions."""
import json
from .question_revisions import QuestionRevisionError


def validate_student_edit(candidate, slot, spec, revision_id, previous, references):
    from .student_generation_checks import validate_student
    bound = dict(slot, question_revision_id=revision_id)
    report = validate_student(candidate, bound, spec, candidate['public']['local_id'], previous, references)
    if report['overall_status'] == 'FAIL':
        codes = ','.join(check['rule_id'] for check in report['rule_checks'] if check['status'] == 'FAIL')
        raise QuestionRevisionError(422, 'STUDENT_EDIT_CONTRACT_INVALID', codes)
    return report


def invalidate_student_files(conn, job):
    sid = job.get('workbench_session_id')
    if not sid:
        return
    conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', ('workbench:' + sid,))
    row = conn.execute('SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE', (sid,)).fetchone()
    if not row or row[1].get('workflow', {}).get('generation_job_id') != job['job_id']:
        raise QuestionRevisionError(412, 'STUDENT_SESSION_CHANGED', 'Reload the current workbench')
    state = row[1]
    state['workflow'].update(stage='failed', failed_stage='rendering',
        failure_reason='STUDENT_CONTENT_REVISION_CHANGED',
        summary='题面已修订，旧学生文件已失效；请从已保存题目重新生成原版式文件。')
    state['workflow'].pop('render_fit_report', None)
    state['task'] = {'id': job['job_id'], 'status': 'COMPLETED', 'stage': 'rendering_required'}
    conn.execute("UPDATE workbench_files SET file=jsonb_set(file,'{status}','\"STALE\"'::jsonb) "
                 "WHERE session_id=%s AND file->>'kind'='generated' AND file->>'job_id'=%s", (sid, job['job_id']))
    conn.execute('UPDATE workbench_sessions SET version=version+1,snapshot=%s::jsonb,updated_at=now() WHERE session_id=%s',
                 (json.dumps(state), sid))
