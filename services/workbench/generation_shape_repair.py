"""Archive old results and authorize only native closure-failed slots for a new revision."""
import copy
import json
from datetime import datetime, timezone
from services.api.repositories import PostgresJobRepository
from services.api.job_attempts import prepare_resume
from services.exam.question_revisions import content_hash
from services.exam.student_generation_checks import validate_student
from .repository import WorkbenchRepository
from .native_effective_slot import effective_native_slot
from .generation_shape_targets import shape_targets
from .generation_retry_repository import assert_retry_frozen
from .plan_resume_guard import digest


def request_shape_repair(session_id, version, key, job_id, authorize, *, repository=None):
    if authorize is not True: raise ValueError('必须明确授权只修复原版式不匹配的题目')
    repo = repository or PostgresJobRepository()
    job = repo.get_by_job_id(job_id)
    h = digest([session_id, version, job_id, 'native-shape-repair', True])
    if not job or job.get('workbench_session_id') != session_id: raise ValueError('当前生成任务不存在')
    for old in job.get('native_shape_repairs', []):
        if old['request_key'] == key:
            if old['request_hash'] != h: raise ValueError('Idempotency-Key冲突')
            return job
    session = WorkbenchRepository(repo).get(session_id)
    if (not session or session['version'] != version or session['exam_id'] != job['exam_id']
            or session['state'].get('task', {}).get('id') != job_id
            or session['state'].get('workflow', {}).get('generation_job_id') != job_id):
        raise ValueError('会话或当前任务已变化')
    rows = repo.results(job_id)
    from .native_template_workflow import native_source
    from .native_display_frames import display_frame_map
    from services.template_documents.repository import TemplateDocumentRepository
    native = session['state']['native_template']
    bundle = TemplateDocumentRepository(repo).get_source_bundle(session['state']['structure']['template_id'])
    frames = display_frame_map(native, native_source(bundle, normalization=native.get('source_normalization')))
    targets = shape_targets(job, native, rows, frames, repository=repo)
    if not targets: raise ValueError('没有需要修复的原版式题面')
    by_slot = {row['slot_id']: row for row in rows}
    rejected = {}
    from services.exam.template_generation import reference_text_for_originality
    references = reference_text_for_originality(job['spec_snapshot'])
    for target in targets:
        slot = next(s for s in job['slots'] if s['slot_id'] == target['slot_id'])
        effective = effective_native_slot(job, slot, repo)
        effective.update(spec_revision=job['spec_revision'], plan_revision=job['revision'],
            question_revision_id=f"{job_id}:{slot['slot_id']}:revalidation")
        row = by_slot[slot['slot_id']]
        previous = [r['candidate']['public'] for r in rows if r['slot_id'] != slot['slot_id']]
        validation = validate_student(row['candidate'], effective, job['spec_snapshot'],
            row['candidate']['public']['local_id'], previous, references)
        if validation['overall_status'] != 'FAIL': raise ValueError('重检已可通过，不应重发题目')
        rejected[slot['slot_id']] = validation
    from services.exam.job_service import GenerationJobService
    if not GenerationJobService.runtime_readiness().get('ready'): raise ValueError('出题服务尚未就绪')
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        for lock in (job['exam_id'], 'workbench:' + session_id):
            conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', (lock,))
        current = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE',
                               (job['exam_id'],)).fetchone()
        state_row = conn.execute('SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE',
                                 (session_id,)).fetchone()
        if (not current or current[0] != job or not state_row or state_row[0] != version
                or state_row[1] != session['state']): raise ValueError('任务或会话版本已变化')
        assert_retry_frozen(conn, session, job)
        selected = conn.execute('SELECT slot_id,candidate,validation,revision FROM generation_job_results '
            'WHERE job_id=%s AND slot_id=ANY(%s) FOR UPDATE', (job_id, list(rejected))).fetchall()
        if len(selected) != len(rejected): raise ValueError('原结果已变化')
        updated = copy.deepcopy(job)
        audit = []
        for slot_id, candidate, old_validation, revision in selected:
            original = by_slot[slot_id]
            if candidate != original['candidate'] or old_validation != original['validation']:
                raise ValueError('原结果已变化')
            sha = content_hash(candidate)
            archived = conn.execute('SELECT content_hash FROM generation_job_result_revisions '
                'WHERE job_id=%s AND slot_id=%s AND revision=%s', (job_id, slot_id, revision)).fetchone()
            if archived and archived[0] != sha: raise ValueError('历史版本身份不一致')
            conn.execute('INSERT INTO generation_job_result_revisions '
                '(job_id,slot_id,revision,content_hash,candidate,validation,origin) '
                'VALUES (%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s) ON CONFLICT DO NOTHING',
                (job_id, slot_id, revision, sha, json.dumps(candidate), json.dumps(old_validation),
                 'teacher_edit' if ':edit:' in old_validation.get('revision', {}).get('question_revision_id', '') else 'generated'))
            conn.execute('UPDATE generation_job_results SET validation=%s::jsonb WHERE job_id=%s AND slot_id=%s AND revision=%s',
                         (json.dumps(rejected[slot_id]), job_id, slot_id, revision))
            slot = next(s for s in updated['slots'] if s['slot_id'] == slot_id)
            slot.update(status='FAIL', replacement_result_revision=revision+1, prior_result_hash=sha,
                native_revision_feedback={'checks': rejected[slot_id]['rule_checks'],
                    'instruction': '只修复原版式文字/图形不匹配，保持冻结组件数、题型、分值和题意。已确认的失败原因：' + '；'.join(c['evidence_summary'] for c in rejected[slot_id]['rule_checks'] if c['status'] == 'FAIL')[:1600]})
            audit.append({'slot_id': slot_id, 'prior_revision': revision, 'prior_result_hash': sha,
                          'revalidation': rejected[slot_id]})
        prepare_resume(updated)
        now = datetime.now(timezone.utc).isoformat()
        updated.setdefault('native_shape_repairs', []).append({'request_key': key, 'request_hash': h,
            'authorize_new_call': True, 'session_version': version, 'job_version': job['version'],
            'created_at': now, 'prior_results': audit})
        updated.update(status='QUEUED', version=job['version']+1, updated_at=now,
            completed_slots=sum(s['status'] in {'READY', 'REVIEW_REQUIRED'} for s in updated['slots']))
        conn.execute('UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s', (json.dumps(updated), job['exam_id']))
        conn.execute('INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,%s) ON CONFLICT DO NOTHING',
                     (job_id, 'dispatch:' + str(updated['version'])))
        draft = conn.execute('SELECT version,state FROM generation_exam_state WHERE exam_id=%s FOR UPDATE',
                             (job['exam_id'],)).fetchone()
        from services.api.job_repository_revisions import _local_ids
        affected = set(rejected)
        for slot_id in rejected: affected.update(_local_ids(by_slot[slot_id]['candidate']))
        changed_draft = copy.deepcopy(draft[1])
        for field in ('adjudications', 'validation'):
            changed_draft[field] = {k: v for k, v in (changed_draft.get(field) or {}).items() if k not in affected}
        conn.execute('UPDATE generation_exam_state SET state=%s::jsonb,version=version+1 WHERE exam_id=%s',
                     (json.dumps(changed_draft), job['exam_id']))
        conn.execute("UPDATE workbench_files SET file=jsonb_set(file,'{status}','\"STALE\"'::jsonb) "
            "WHERE session_id=%s AND file->>'kind'='generated' AND file->>'job_id'=%s", (session_id, job_id))
        state = copy.deepcopy(session['state'])
        for field in ('failure_reason', 'failed_stage', 'render_fit_report'):
            state['workflow'].pop(field, None)
        state['workflow'].update(stage='generating', summary='正在只修复原版式组件不匹配的题，其他题和蓝图保留。')
        state['task'] = {'id': job_id, 'status': 'QUEUED', 'stage': 'generation', 'progress': None}
        conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb,version=version+1,updated_at=now() '
                     'WHERE session_id=%s AND version=%s', (json.dumps(state), session_id, version))
    return updated
