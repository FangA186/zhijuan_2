"""Explicit, append-only continuation of a paused visual-review job."""
import copy
from hashlib import sha256
from uuid import uuid4
from services.workbench.repository import WorkbenchConflict
from .repository_base import now
from .layout_continuation import continuation_binding
from .layout_review_history import inherited_history, assert_latest_review


class DraftLayoutContinueMixin:
    def continue_layout_review(self, sid, version, key, previous_job_id, content_revision,
                               candidate_sha256, authorize_model=False):
        if authorize_model is not True:
            raise ValueError('继续复核会消耗模型tokens，需要明确授权')
        command = 'draft-layout-continue:' + sid + ':' + key
        request_hash = self.hash([sid, version, previous_job_id, content_revision,
                                  candidate_sha256, True])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            prior = self._prior(conn, sid, command, request_hash)
            if prior:
                return prior['job_id']
            row = self._session(conn, sid, lock=True)
            if row[1] != version:
                raise WorkbenchConflict('会话已变化，请刷新后继续复核')
            self._assert_idle(conn, row[2])
            spec, content_rev, scoring_rev = self._draft(conn, sid, lock=True)
            if content_rev != content_revision:
                raise WorkbenchConflict('内容已变化，请重新预览后再确认')
            current = self._content(conn, sid, content_rev)
            previous_row = conn.execute(
                'SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE',
                ('draft-layout:' + previous_job_id,)).fetchone()
            previous = previous_row[0] if previous_row else {}
            if previous.get('session_id') != sid:
                raise WorkbenchConflict('版式任务不属于当前会话')
            assert_latest_review(conn, sid, previous)
            binding = continuation_binding(previous, current, content_revision, candidate_sha256)
            result = previous.get('result')
            if not isinstance(result, dict) or not isinstance(result.get('compiled'), dict):
                raise WorkbenchConflict('暂停任务缺少已复核候选，不能继续')
            asset = next((item for item in result.get('previews', [])
                          if item.get('media_type') != 'application/pdf'), None)
            if not asset:
                raise WorkbenchConflict('暂停任务缺少候选Word文件')
            from services.template_search.storage import TemplateFileStore
            from .layout_adoption_guard import assert_canonical_candidate
            store = TemplateFileStore()
            scoring = self._scoring(conn, sid, scoring_rev) if scoring_rev else None
            files = assert_canonical_candidate(previous, spec, scoring, store)
            raw = store.read(asset['storage_key'])
            if sha256(raw).hexdigest() != candidate_sha256 or asset.get('sha256') != candidate_sha256:
                raise WorkbenchConflict('候选Word文件与确认哈希不一致，请重新预览')

            job_id = str(uuid4())
            review = copy.deepcopy((result.get('visual_review') or previous.get('visual_review') or {}))
            previous['status'] = 'CONTINUED'
            previous['continued_by_job_id'] = job_id
            previous['visual_review'] = {**review, 'can_continue': False,
                                         'blocked_reason': '已由用户明确确认继续复核'}
            if isinstance(previous.get('result'), dict):
                previous['result']['visual_review'] = copy.deepcopy(previous['visual_review'])
            self._set_job(conn, previous)
            payload = copy.deepcopy(previous['input'])
            payload.pop('reuse_proposal', None)
            payload.pop('resume_compiled', None)
            payload.pop('skip_visual_review', None)
            payload['resume_compiled'] = copy.deepcopy(result['compiled'])
            payload['resume_previews'] = list(files.values())
            payload['continuation'] = {
                'previous_job_id': previous_job_id,
                'candidate_sha256': candidate_sha256,
                'content_revision': content_revision,
                'authorized_rounds': binding['repair_limit'] - binding['applied_repair_rounds'],
            }
            job = {
                'job_id': job_id, 'exam_id': 'draft-layout:' + job_id, 'session_id': sid,
                'job_kind': 'draft_layout', 'status': 'QUEUED', 'stage': 'layout', 'version': 1,
                'created_at': now(), 'updated_at': now(), 'started_at': None,
                'attempts': [], 'usage': {}, 'repair_rounds': binding['applied_repair_rounds'],
                'repair_limit': binding['repair_limit'], 'manual_authorized': True,
                **inherited_history(previous),
                'explicit_continuations': int(previous.get('explicit_continuations') or 0) + 1,
                'visual_review': {**review, 'status': 'PENDING', 'can_continue': False,
                                  'blocked_reason': None}, 'input': payload,
            }
            self._insert_job(conn, job)
            state = copy.deepcopy(row[2])
            state['draft_layout_job_id'] = job_id
            state['task'] = {'id': job_id, 'status': 'QUEUED', 'kind': 'draft_layout'}
            self._save_state(conn, sid, state)
            self._command(conn, command, sid, version, request_hash, {'job_id': job_id})
            return job_id
