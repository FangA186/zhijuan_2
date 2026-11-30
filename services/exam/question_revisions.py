"""Validation and tokens for optimistic, persisted teacher question edits."""
from __future__ import annotations

import copy
import hashlib
import json
import re


class QuestionRevisionError(ValueError):
    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.code = code


def parse_edit_revision(value: str | None) -> str:
    if value is None:
        raise QuestionRevisionError(428, "EDIT_REVISION_REQUIRED", "Reload the question before saving")
    token = value.strip()
    if token.startswith('"') and token.endswith('"'):
        token = token[1:-1]
    if not re.fullmatch(r"[0-9a-f]{64}", token):
        raise QuestionRevisionError(422, "EDIT_REVISION_INVALID", "Invalid edit revision token")
    return token


def canonical_candidate(candidate: dict) -> dict:
    result = copy.deepcopy(candidate)
    result.pop("edit_revision", None)
    return result


def content_hash(candidate: dict) -> str:
    payload = json.dumps(canonical_candidate(candidate), ensure_ascii=False, sort_keys=True,
                         separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def edit_revision_token(job_id: str, slot_id: str, revision: int, candidate: dict) -> str:
    binding = {"job_id": job_id, "slot_id": slot_id, "revision": revision,
               "content_hash": content_hash(candidate)}
    payload = json.dumps(binding, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def validate_edit(candidate: dict, slot: dict, spec: dict, question_revision_id: str,
                  *, previous_questions=(), reference_text=()) -> dict:
    from services.agent_runtime.validation.schema_validator import SchemaValidationError, validate_candidate as validate_schema
    from services.validators.candidate import validate_candidate as validate_report

    clean = canonical_candidate(candidate)
    try:
        validate_schema(clean)
    except (SchemaValidationError, TypeError, ValueError) as exc:
        raise QuestionRevisionError(422, "CANDIDATE_SCHEMA_INVALID", "Candidate does not match the question schema") from exc
    bound_slot = copy.deepcopy(slot)
    bound_slot["question_revision_id"] = question_revision_id
    report = validate_report(clean, bound_slot, spec, materials=spec.get('provided_materials', []),
                             previous_questions=previous_questions, reference_text=reference_text)
    hard_checks = {"STRUCTURE", "ANSWER_AND_RUBRIC", "SLOT", "SHARED_MATERIAL_BINDING"}
    failed = {check.get("rule_id") for check in report.get("rule_checks", [])
              if check.get("status") == "FAIL" and check.get("rule_id") in hard_checks}
    if failed:
        raise QuestionRevisionError(422, "CANDIDATE_CONTRACT_INVALID", "Candidate violates its frozen structure or score")
    report['item_id'] = clean['public']['local_id']
    # Rebind integrity after item ID normalization, with no old blind/reviewer evidence.
    report['evidence_hash'] = hashlib.sha256(json.dumps(
        {key: value for key, value in report.items() if key != 'evidence_hash'},
        ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    return report


def invalidated_validation(local_id: str, revision_id: str, spec_revision: int,
                           plan_revision: int, candidate: dict) -> dict:
    digest = content_hash(candidate)
    record = {
        "item_id": local_id,
        "overall_status": "REVIEW",
        "rule_checks": [{"rule_id": "CONTENT_REVISION_CHANGED", "check_code": "CONTENT_REVISION_CHANGED",
            "category": "structure", "name": "题目内容已修订", "status": "REVIEW", "severity": "major",
            "manual_allowed": False, "evidence_type": "human", "checker_id": "question-revision-workflow",
            "checker_version": "1", "content_hash": digest,
            "evidence_summary": "题面、材料、答案或评分已修改；旧检查与裁决不再适用于此版本。"}],
        "content_hash": digest,
        "revision": {"spec_revision": spec_revision, "plan_revision": plan_revision,
                     "question_revision_id": revision_id},
        "checker_id": "question-revision-workflow", "checker_version": "1",
        "evidence_type": "human", "blind_evidence": None,
    }
    payload = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    record["evidence_hash"] = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return record
