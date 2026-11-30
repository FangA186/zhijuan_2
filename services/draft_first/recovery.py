"""Version-protected recovery of a paused draft generation candidate.

No model call: the candidate was already authored. Recovery only re-admits it under the
current generation checks and creates a new editable content revision.
"""
from __future__ import annotations

import copy
import json

from .repository_base import WorkbenchConflict, now
from .setup_state import require_setup
from .validation import validate_paper


class RecoveryError(ValueError):
    """The paused candidate cannot be recovered under the current session state."""


def recover_paused_generation(repository, session_id, job_id, *, expected_version=None):
    repo = repository
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        repo._lock(conn, session_id)
        exam_id, version, state = repo._session(conn, session_id, lock=True)
        if expected_version is not None and version != expected_version:
            raise WorkbenchConflict('工作会话版本已变化，请刷新后重试')
        row = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE",
                           (job_id,)).fetchone()
        if not row:
            raise RecoveryError('初稿任务不存在')
        job = copy.deepcopy(row[0])
        if job.get('job_kind') != 'draft_generation' or job.get('status') != 'PAUSED':
            raise RecoveryError('只能恢复已暂停的出题任务')
        if job.get('session_id') != session_id:
            raise RecoveryError('该任务不属于当前会话')
        setup = state.get('draft_setup') or {}
        if setup.get('generation_job_id') != job_id:
            raise RecoveryError('会话已有更新的出题任务或设置，不能恢复旧候选')
        require_setup(conn, session_id, state, job['input'].get('setup_id'))
        spec, content_rev, scoring_rev = repo._draft(conn, session_id, lock=True)
        recovered = conn.execute(
            "SELECT revision FROM draft_first_content_revisions WHERE session_id=%s AND created_by=%s "
            "ORDER BY revision DESC LIMIT 1", (session_id, 'recovered:' + job_id)).fetchone()
        if recovered:
            if (state.get('task') or {}).get('status') == 'PAUSED':
                state = copy.deepcopy(state)
                state['task'] = None
                repo._save_state(conn, session_id, state)
            return {'revision': recovered[0], 'recovered': False, 'already_recovered': True}
        if content_rev:
            raise RecoveryError('会话已有更新内容，不能覆盖或重复恢复')
        from .candidate_store import load_candidate
        candidate = load_candidate(job)
        if not isinstance(candidate, dict) or not isinstance(candidate.get('paper'), dict):
            raise RecoveryError('暂停任务没有可用的候选初稿')
        from .generation_validation import check_generation
        try:
            checked = check_generation(job, candidate)
        except (ValueError, KeyError, TypeError) as exc:
            raise RecoveryError('候选稿不符合当前初稿入库条件：' + str(exc)[:300]) from exc
        revision = content_rev + 1
        document = validate_paper({**checked['paper'], 'revision': revision})
        digest = repo.hash(document)
        conn.execute('INSERT INTO draft_first_content_revisions(session_id,revision,document,content_hash,created_by) '
                     'VALUES (%s,%s,%s::jsonb,%s,%s)',
                     (session_id, revision, json.dumps(document, ensure_ascii=False), digest,
                      'recovered:' + job_id))
        previous_header = (spec or {}).get('paper_header') or {}
        spec = {**copy.deepcopy(job['input']['spec']), 'scoring_intent': checked['scoring_intent']}
        if previous_header and not spec.get('paper_header'):
            spec['paper_header'] = copy.deepcopy(previous_header)
        conn.execute('UPDATE draft_first_sessions SET spec=%s::jsonb,content_revision=%s,binding_revision=0,'
                     'layout_revision=0,updated_at=now() WHERE session_id=%s',
                     (json.dumps(spec, ensure_ascii=False), revision, session_id))
        repo._invalidate(conn, session_id)
        job.update(recovered_content_revision=revision, recovered_at=now(), updated_at=now())
        repo._set_job(conn, job)
        state = copy.deepcopy(state)
        if state.get('draft_setup'):
            state['draft_setup']['generated_content_revision'] = revision
        state['draft_first'] = {'status': document['status'], 'job_id': job_id, 'job_status': 'PAUSED',
                                'content_revision': revision, 'scoring_revision': scoring_rev,
                                'error': None, 'recovered': True}
        # The paused job record stays in generation_jobs; the workbench returns to normal
        # editing so the recovered draft is not shown as a failed active task.
        state['task'] = None
        repo._save_state(conn, session_id, state)
        return {'revision': revision, 'content_hash': digest, 'status': document['status'],
                'recovered': True, 'exam_id': exam_id}


def recover_paused_generation_for_session(repository, session_id, *, expected_version=None):
    """Recover the latest paused generation that still belongs to the current setup."""
    with repository.psycopg.connect(repository.dsn) as conn:
        rows = conn.execute(
            "SELECT snapshot->>'job_id' FROM generation_jobs WHERE snapshot->>'session_id'=%s "
            "AND snapshot->>'job_kind'='draft_generation' AND snapshot->>'status'='PAUSED' "
            "ORDER BY (snapshot->>'updated_at')::timestamptz DESC", (session_id,)).fetchall()
    errors = []
    for (job_id,) in rows:
        try:
            return recover_paused_generation(repository, session_id, job_id,
                                             expected_version=expected_version)
        except (RecoveryError, WorkbenchConflict) as exc:
            errors.append(f'{job_id}: {exc}')
    raise RecoveryError('没有可恢复的暂停候选稿' + ('：' + '；'.join(errors[:2]) if errors else ''))
