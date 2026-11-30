"""Atomic append-only revision history for persisted generation results."""
from __future__ import annotations

import copy
import json
from datetime import datetime, timezone

ACTIVE = {"QUEUED", "RUNNING", "PAUSED", "RECONCILING", "CANCEL_REQUESTED", "CANCELLING"}


def _published(state: dict, job: dict) -> bool:
    if state.get("spec", {}).get("status") == "PUBLISHED":
        return True
    revision, exam_id = job.get("revision"), job.get("exam_id")
    records = list((state.get("publications") or {}).values()) + (state.get("published_exams") or [])
    return any(isinstance(row, dict) and row.get("status") == "PUBLISHED"
               and row.get("revision") == revision and row.get("exam_id") == exam_id for row in records)


def _local_ids(candidate: dict) -> set[str]:
    found: set[str] = set()
    def walk(question: dict) -> None:
        local_id = question.get("local_id")
        if isinstance(local_id, str):
            found.add(local_id)
        for child in question.get("children", []):
            if isinstance(child, dict):
                walk(child)
    if isinstance(candidate.get("public"), dict):
        walk(candidate["public"])
    return found


class JobRepositoryRevisionMixin:
    def revise_candidate(self, exam_id: str, local_id: str, candidate: dict,
                         expected_token: str) -> dict:
        from services.exam.question_revisions import (
            QuestionRevisionError, canonical_candidate, content_hash, edit_revision_token, validate_edit,
        )
        canonical = canonical_candidate(candidate)
        if canonical.get("public", {}).get("local_id") != local_id:
            raise QuestionRevisionError(422, "QUESTION_ID_MISMATCH", "Question ID mismatch")
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", (exam_id,))
            job_row = conn.execute(
                "SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE", (exam_id,)
            ).fetchone()
            if not job_row:
                raise QuestionRevisionError(404, "CURRENT_JOB_MISSING", "No persisted generation result exists")
            job = copy.deepcopy(job_row[0])
            if job.get("status") in ACTIVE:
                raise QuestionRevisionError(409, "GENERATION_ACTIVE", "Wait for the active generation task")
            if job.get("status") not in {"COMPLETED", "PARTIAL_FAILED"}:
                raise QuestionRevisionError(409, "GENERATION_NOT_EDITABLE", "The current generation result is not editable")
            draft_row = conn.execute(
                "SELECT version,state FROM generation_exam_state WHERE exam_id=%s FOR UPDATE", (exam_id,)
            ).fetchone()
            if not draft_row:
                raise QuestionRevisionError(412, "SPECIFICATION_CHANGED", "Reload the current exam before editing")
            draft = copy.deepcopy(draft_row[1])
            plan = (draft.get("blueprint") or {})
            plan_snapshot = (job.get("plan_snapshot") or {})
            current_spec = conn.execute(
                "SELECT spec_revision FROM generation_exam_revisions WHERE exam_id=%s", (exam_id,)
            ).fetchone()
            if (_published(draft, job)):
                raise QuestionRevisionError(409, "PUBLISHED_SNAPSHOT_IMMUTABLE", "Published exam snapshots cannot be edited")
            if (not current_spec or current_spec[0] != job.get("spec_revision")
                    or draft.get("spec_revision") != job.get("spec_revision")
                    or not plan.get("confirmed") or plan.get("revision") != job.get("revision")
                    or plan.get("plan_hash") != plan_snapshot.get("plan_hash")):
                raise QuestionRevisionError(412, "SPECIFICATION_CHANGED", "Reload the current exam before editing")
            result_rows = conn.execute(
                "SELECT slot_id,candidate,validation,revision FROM generation_job_results "
                "WHERE job_id=%s AND candidate->'public'->>'local_id'=%s FOR UPDATE",
                (job["job_id"], local_id),
            ).fetchall()
            if len(result_rows) != 1:
                raise QuestionRevisionError(404, "QUESTION_RESULT_MISSING", "Question is not part of the current result")
            slot_id, old_candidate, old_validation, revision = result_rows[0]
            actual_token = edit_revision_token(job["job_id"], slot_id, revision, old_candidate)
            if actual_token != expected_token:
                raise QuestionRevisionError(412, "EDIT_REVISION_STALE", "Question changed; reload before saving")
            slot = next((copy.deepcopy(row) for row in job.get("slots", []) if row.get("slot_id") == slot_id), None)
            if not slot:
                raise QuestionRevisionError(412, "QUESTION_SLOT_STALE", "Question slot changed; reload before saving")
            next_revision = revision + 1
            revision_id = f"{job['job_id']}:{slot_id}:edit:{next_revision}"
            spec = job['spec_snapshot']
            reference_text = []
            if spec.get('confirmed_template'):
                from services.exam.template_generation import reference_text_for_originality
                try:
                    reference_text = reference_text_for_originality(spec)
                except ValueError as exc:
                    raise QuestionRevisionError(409, 'REFERENCE_EVIDENCE_UNAVAILABLE',
                                                'Trusted reference evidence is unavailable') from exc
            previous_rows = conn.execute(
                "SELECT candidate FROM generation_job_results WHERE job_id=%s AND slot_id<>%s",
                (job['job_id'], slot_id),
            ).fetchall()
            bound_slot = {**slot, 'spec_revision': job['spec_revision'], 'plan_revision': job['revision']}
            if job.get('generation_mode') == 'student_only':
                from services.workbench.native_effective_slot import effective_native_slot
                from services.exam.student_revision import validate_student_edit
                bound_slot = effective_native_slot(job, bound_slot, self)
                validation = validate_student_edit(canonical, bound_slot, spec, revision_id,
                    [row[0]['public'] for row in previous_rows], reference_text)
            else:
                validation = validate_edit(canonical, bound_slot, spec, revision_id,
                    previous_questions=[row[0]['public'] for row in previous_rows], reference_text=reference_text)
            digest = content_hash(old_candidate)
            origin = "generated" if revision == 1 else "teacher_edit"
            conn.execute(
                "INSERT INTO generation_job_result_revisions "
                "(job_id,slot_id,revision,content_hash,candidate,validation,origin) "
                "VALUES (%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s)",
                (job["job_id"], slot_id, revision, digest, json.dumps(old_candidate),
                 json.dumps(old_validation), origin),
            )
            updated = conn.execute(
                "UPDATE generation_job_results SET candidate=%s::jsonb,validation=%s::jsonb,revision=%s "
                "WHERE job_id=%s AND slot_id=%s AND revision=%s RETURNING revision",
                (json.dumps(canonical), json.dumps(validation), next_revision, job["job_id"], slot_id, revision),
            ).fetchone()
            if not updated:
                raise QuestionRevisionError(412, "EDIT_REVISION_STALE", "Question changed; reload before saving")
            for item in job["slots"]:
                if item.get("slot_id") == slot_id:
                    item["status"] = "FAIL" if validation['overall_status'] == 'FAIL' else "REVIEW_REQUIRED"
                    item['question_revision_id'] = revision_id
            job["version"] += 1
            job["updated_at"] = datetime.now(timezone.utc).isoformat()
            conn.execute("UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s",
                         (json.dumps(job), exam_id))
            affected = _local_ids(old_candidate) | _local_ids(canonical) | {slot_id}
            state = draft.get("adjudications") or {}
            draft["adjudications"] = {key: value for key, value in state.items() if key not in affected}
            validations = draft.get("validation") or {}
            draft["validation"] = {key: value for key, value in validations.items() if key not in affected}
            conn.execute("UPDATE generation_exam_state SET version=%s,state=%s::jsonb WHERE exam_id=%s",
                         (draft_row[0] + 1, json.dumps(draft), exam_id))
            if job.get('generation_mode') == 'student_only':
                from services.exam.student_revision import invalidate_student_files
                invalidate_student_files(conn, job)
            saved = copy.deepcopy(canonical)
            saved["edit_revision"] = edit_revision_token(job["job_id"], slot_id, next_revision, canonical)
            return saved
