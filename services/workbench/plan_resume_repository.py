"""Atomic plan reuse, generation outbox and session linkage under all identity locks."""
import copy
import json
from .plan_resume_guard import digest, freeze_layout, validate_plan
from .repository import WorkbenchConflict


def admit_plan_resume(repo, session, requested_version, draft, planning, source, job):
    exam_id, session_id = session['exam_id'], session['session_id']
    authorization = job['plan_resume_authorization']
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        for key in (exam_id, 'workbench:' + session_id):
            conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', (key,))
        row = conn.execute('SELECT version,snapshot,exam_id FROM workbench_sessions '
                           'WHERE session_id=%s FOR UPDATE', (session_id,)).fetchone()
        state = conn.execute('SELECT state FROM generation_exam_state WHERE exam_id=%s FOR UPDATE',
                             (exam_id,)).fetchone()
        revision = conn.execute('SELECT spec_revision FROM generation_exam_revisions '
                                'WHERE exam_id=%s FOR SHARE', (exam_id,)).fetchone()
        planrow = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE',
                               ('planning:' + exam_id,)).fetchone()
        src = conn.execute('SELECT source_revision,source_bundle FROM exam_template_document_sources '
            'WHERE template_id=%s FOR SHARE', (job['spec_snapshot']['confirmed_template']['template_id'],)).fetchone()
        current = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE',
                               (exam_id,)).fetchone()
        if (not row or row[0] != session['version'] or row[1] != session['state'] or row[2] != exam_id
                or not state or state[0] != draft or not revision or revision[0] != job['spec_revision'] or not planrow or planrow[0] != planning
                or not src or src[0] != source[0] or src[1] != source[1]):
            raise WorkbenchConflict('会话、规划、规格或原件已变化')
        validate_plan(session, state[0], planrow[0], planning['job_id'],
                      job['plan_snapshot']['plan_hash'])
        reference = job['spec_snapshot']['confirmed_template']
        template = conn.execute('SELECT current_version FROM exam_templates WHERE template_id=%s FOR SHARE',
                                (reference['template_id'],)).fetchone()
        confirmation = conn.execute('SELECT template_id,template_version,structure_version,target_region '
            'FROM exam_template_confirmations WHERE confirmation_id=%s FOR SHARE',
            (reference['confirmation_id'],)).fetchone()
        if (not template or template[0] != reference['template_version'] or not confirmation
                or str(confirmation[0]) != reference['template_id']
                or tuple(confirmation[1:]) != tuple(reference[k] for k in
                    ('template_version', 'structure_version', 'target_region'))):
            raise ValueError('模板确认版本已变化')
        layout = freeze_layout(session, src[1], authorization['layout_mode'])
        if layout != job['reference_layout_snapshot']:
            raise WorkbenchConflict('锁定排版已变化')
        if job.get('native_layout_overlay') is not None:
            from .plan_native_overlay import validate_native_overlay
            for slot in job['slots']: validate_native_overlay(job, slot)
        if current:
            previous = current[0]
            prior = previous.get('plan_resume_authorization') or {}
            if prior.get('request_key') == authorization['request_key']:
                if prior.get('request_hash') != authorization['request_hash']:
                    raise ValueError('Idempotency-Key冲突')
            elif requested_version != session['version']:
                raise WorkbenchConflict('工作会话版本已变化')
            if (previous.get('spec_revision') != job['spec_revision']
                    or previous.get('spec_snapshot') != job['spec_snapshot']
                    or previous.get('generation_mode') != job['generation_mode']
                    or (previous.get('plan_snapshot') or {}).get('plan_hash') != job['plan_snapshot']['plan_hash']
                    or previous.get('reference_layout_snapshot') != layout
                    or previous.get('workbench_session_id') != session_id):
                raise ValueError('已有不同规划、模式或排版任务；请先核对旧任务')
            # Every existing state, including UNKNOWN/RECONCILING, is returned without dispatch.
            return copy.deepcopy(previous)
        if requested_version != session['version']:
            raise WorkbenchConflict('工作会话版本已变化')
        workflow = copy.deepcopy(session['state'].get('workflow') or {})
        from .plan_resume_bootstrap import completed_bootstrap_task
        current_task_ok = ((session['state'].get('task') or {}).get('id') == planning['job_id']
            or completed_bootstrap_task(conn, session, draft, source))
        if (not current_task_ok
                or workflow.get('generation_job_id') or workflow.get('stage') not in {'blocked', 'failed', 'ready', 'planning'}):
            raise ValueError('当前会话已有不同业务任务')
        conn.execute('INSERT INTO generation_jobs(exam_id,snapshot) VALUES (%s,%s::jsonb)',
                     (exam_id, json.dumps(job)))
        conn.execute("INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,'dispatch:1')",
                     (job['job_id'],))
        workflow.update(stage='generating', generation_job_id=job['job_id'],
            authorization=authorization['request_key'], authorized_spec_revision=job['spec_revision'],
            summary='复用已完成蓝图，正在按已锁定原版式生成题目；没有重新规划。')
        for key in ('failure_reason', 'failed_stage'):
            workflow.pop(key, None)
        snapshot = copy.deepcopy(session['state'])
        snapshot.update(workflow=workflow, task={'id': job['job_id'], 'status': 'QUEUED',
                                                'stage': 'generation', 'progress': None})
        cursor = conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb,version=version+1,'
            'updated_at=now() WHERE session_id=%s AND version=%s',
            (json.dumps(snapshot), session_id, requested_version))
        if cursor.rowcount != 1:
            raise WorkbenchConflict('会话版本已变化')
    return copy.deepcopy(job)
