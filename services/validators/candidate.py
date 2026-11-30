from __future__ import annotations

import hashlib
import copy
import json
import re
from typing import Any

import jsonschema

from services.agent_runtime.validation.schema_validator import load_schema
from services.diagram_assets import diagram_asset_matches
from .scoring import scoring_errors, answer_text_conflicts
from .diversity import same_paper_check
from .originality import check_originality
from .material_groups import matches_frozen_group

CHECKER_ID = "candidate-deterministic"
CHECKER_VERSION = "15"


def _stable(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _stable(v) for k, v in value.items() if k not in {"created_at", "updated_at", "checked_at"}}
    if isinstance(value, list):
        return [_stable(v) for v in value]
    return value


def _public_text(question):
    parts = [block.get("text", "") for block in question.get("prompt", []) if block.get("type") == "text"]
    parts.extend(block.get("text", "") for option in question.get("options", [])
                 for block in option.get("content", []) if block.get("type") == "text")
    return "\n".join([*parts, *[_public_text(child) for child in question.get("children", [])]])


def _poem_key(title):
    text = re.sub(r"\s+", "", str(title).strip())
    match = re.search(r"《([^》]+)》", text)
    return match.group(1) if match else text


def validate_candidate(candidate: dict, slot: dict, spec: dict, blind_report: Any = None, *, materials: Any = None,
                       previous_questions=(), reference_text=()) -> dict:
    """Check a candidate against its frozen slot. REVIEW means semantic proof is absent."""
    bound = {"candidate": candidate, "slot": slot, "spec": spec, "materials": materials,
             "reference_text_hash": hashlib.sha256("\n".join(reference_text).encode()).hexdigest(),
             "checker_id": CHECKER_ID, "checker_version": CHECKER_VERSION, "previous_public_questions": previous_questions}
    raw = json.dumps(_stable(bound), ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    content_hash = hashlib.sha256(raw.encode()).hexdigest()
    item_id = slot.get("slot_id") or candidate.get("public", {}).get("local_id", "unknown")
    revision = {key: slot.get(key, spec.get(key)) for key in
                ("spec_revision", "plan_revision", "question_revision_id")}
    checks = []

    def check(code: str, status: str, detail: str, *, manual: bool = False) -> None:
        checks.append({"rule_id": code, "check_code": code, "category": "deterministic" if code != "MATH_TRUTH" else "math_truth",
                       "name": code, "status": status, "severity": "major" if status == "FAIL" else "info",
                       "manual_allowed": manual, "evidence_summary": detail, "checker_id": CHECKER_ID,
                       "checker_version": CHECKER_VERSION, "evidence_type": "deterministic", "content_hash": content_hash})

    try:
        jsonschema.validate(candidate, load_schema("candidate.schema.json"))
    except jsonschema.ValidationError as exc:
        path = "/".join(str(p) for p in exc.absolute_path)
        check("STRUCTURE", "FAIL", f"Candidate schema invalid at {path or '<root>'}: {exc.validator}")
    except (TypeError, ValueError):
        check("STRUCTURE", "FAIL", "Candidate schema invalid: unsupported input type")
    else:
        check("STRUCTURE", "PASS", "Candidate matches approved schema")
        questions = []
        def collect(q: dict) -> None:
            questions.append(q)
            for child in q["children"]:
                collect(child)
        collect(candidate["public"])
        leaves = [q for q in questions if q["kind"] != "material_group"]
        answers = candidate["private"]["answers"]
        qids = [q["local_id"] for q in questions]
        aids = [a["local_question_id"] for a in answers]
        valid = len(qids) == len(set(qids)) and sorted(aids) == sorted(q["local_id"] for q in leaves)
        scoring_details, conflicts = [], []
        for q in leaves:
            a = next((a for a in answers if a["local_question_id"] == q["local_id"]), None)
            if a is None:
                continue
            opts = [o["id"] for o in q["options"]]
            selected = a["correct_option_ids"]
            valid &= len(opts) == len(set(opts)) and len(selected) == len(set(selected))
            valid &= set(selected) <= set(opts)
            if q["kind"] in ("single_choice", "true_false"):
                valid &= a["answer_kind"] == "selection" and len(selected) == 1
            elif q["kind"] == "multiple_choice":
                valid &= a["answer_kind"] == "selection" and len(selected) >= 2
            else:
                valid &= not selected and a["answer_kind"] != "selection"
            scoring_details.extend(scoring_errors(q, a, spec))
            conflicts.extend(answer_text_conflicts(q, a))
            valid &= len({r["id"] for r in a["rubric"]}) == len(a["rubric"])
        check("ANSWER_AND_RUBRIC", "PASS" if valid and not scoring_details else "FAIL",
              "；".join(scoring_details) or "Answer references, option IDs, cardinality and rubric totals checked")
        check("ANSWER_TEXT_CONSISTENCY", "FAIL" if conflicts else "PASS",
              "；".join(conflicts) or "No conflicting explicit option declaration detected; not a semantic proof")
        total = sum(q["score_x100"] for q in leaves)
        slot_score = slot.get("score_x100")
        slot_ok = candidate["public"]["kind"] == slot.get("kind") and total == slot_score
        material = slot.get("material_id")
        if material:
            slot_ok &= material in candidate["public"]["material_ids"]
        check("SLOT", "PASS" if slot_ok else "FAIL", f"Leaf score {total}; slot score {slot_score}; kind/material checked")
        curriculum_match = slot.get("template_curriculum_match") or {}
        match_is_exact = curriculum_match.get("grade_match") == "exact"
        version_is_known = curriculum_match.get("textbook_generation") is not None
        source_match = curriculum_match.get("source_match") or {}
        warnings = [*(curriculum_match.get("match_warnings") or []), *(source_match.get("warnings") or [])]
        source_mismatch = bool(source_match.get("mismatched") or source_match.get("unknown"))
        curriculum_status = "PASS" if match_is_exact and version_is_known and not warnings and not source_mismatch else "REVIEW"
        curriculum_detail = "教材学段、学科、年级、册次和新旧版本可核对"
        if curriculum_status == "REVIEW":
            axes = sorted(set(source_match.get("mismatched", [])) | set(source_match.get("unknown", [])))
            curriculum_detail = "模板教材适用性待复核：" + ("、".join(axes) or "目录未核实")
        check("TEMPLATE_CURRICULUM_MATCH", curriculum_status,
              curriculum_detail, manual=curriculum_status == "REVIEW")
        if slot.get("kind") == "material_group":
            group_id = slot.get("material_group_id")
            group_ok = matches_frozen_group(candidate["public"], slot)
            check("SHARED_MATERIAL_BINDING", "PASS" if group_ok else "FAIL",
                  "Shared material and every child are bound to one frozen generation unit")
        binding = slot.get("chinese_binding") or {}
        if binding.get("kind") == "poetry":
            allowed = (spec.get("chinese_config") or {}).get("poetry_list", [])
            allowed_keys = {_poem_key(work) for work in allowed}
            binding_ok = bool(allowed_keys) and binding.get("allowed_works") == allowed
            check("CHINESE_POETRY_BINDING", "PASS" if binding_ok else "FAIL",
                  "诗文题槽与教师选择的允许篇目绑定一致")
            text = _public_text(candidate["public"])
            reference_titles = {_poem_key(title) for title in
                                re.findall(r"《([^》]{1,30})》", "\n".join(reference_text))}
            candidate_titles = {_poem_key(title) for title in re.findall(r"《([^》]{1,30})》", text)}
            copied_titles = (reference_titles - allowed_keys) & candidate_titles
            if copied_titles:
                check("CHINESE_POETRY_CONTENT", "FAIL", "题面使用了教师未选择的参考卷篇目")
            elif candidate_titles & allowed_keys:
                check("CHINESE_POETRY_CONTENT", "PASS", "题面显式引用教师允许的古诗文篇目")
            else:
                check("CHINESE_POETRY_CONTENT", "REVIEW", "题面未显式标注允许篇目，需人工确认具体引用", manual=True)
        elif binding.get("kind") == "essay":
            config = spec.get("chinese_config") or {}
            prompt = config.get("writing_prompt", "")
            binding_ok = bool(prompt.strip()) and binding.get("writing_prompt") == prompt
            check("CHINESE_ESSAY_BINDING", "PASS" if binding_ok else "FAIL",
                  "作文题槽与教师作文要求绑定一致")
            check("CHINESE_ESSAY_CONTENT", "PASS" if prompt and prompt in _public_text(candidate["public"]) else "REVIEW",
                  "作文题面包含教师要求" if prompt and prompt in _public_text(candidate["public"]) else "作文题面需人工核对是否落实教师要求",
                  manual=not (prompt and prompt in _public_text(candidate["public"])))
        blocks = [block for q in questions for block in q["prompt"]]
        blocks.extend(block for q in questions for option in q["options"] for block in option["content"])
        blocks.extend(block for answer in answers for block in answer["solution"])
        unresolved = [block.get("asset_id", "unmaterialized") for block in blocks
                      if block["type"] == "diagram" or
                      (block["type"] == "asset" and
                       not diagram_asset_matches(block["asset_id"], block["alt"]))]
        check("ASSET_INTEGRITY", "FAIL" if unresolved else "PASS",
              f"{len(unresolved)} missing, corrupt, or untrusted diagram assets; local assets checked")
    from services.exam.english_constraints import english_scope_check
    english_check = english_scope_check(spec, candidate if not any(
        c['rule_id'] == 'STRUCTURE' and c['status'] == 'FAIL' for c in checks) else None)
    if english_check:
        check("ENGLISH_VOCAB_SCOPE", *english_check, manual=english_check[0] == "REVIEW")
    if previous_questions:
        diversity_status, detail = same_paper_check(candidate.get("public", {}), previous_questions)
        check("IN_PAPER_DIVERSITY", diversity_status, detail, manual=diversity_status == "REVIEW")
    originality_status, originality_detail, originality_code = check_originality(
        candidate.get("public", {}), reference_text, slot)
    check(originality_code, originality_status, originality_detail, manual=originality_status == "REVIEW")
    check("MATH_TRUTH", "REVIEW", "No trusted mathematical proof or supported AST verification supplied", manual=True)
    if hasattr(blind_report, "to_dict"):
        blind_report = blind_report.to_dict()
    if isinstance(blind_report, dict):
        same = blind_report.get("is_same_model")
        match = blind_report.get("match_reference")
        model = blind_report.get("model_id")
        detail = f"Blind comparison reported {'agreement' if match is True else 'disagreement' if match is False else 'unknown'}; " \
                 f"{'SAME_MODEL' if same is True else 'model relationship unknown'}; model={str(model)[:80] if model else 'unknown'}; not proof"
    else:
        detail = "Blind comparison missing or unsupported; requires review"
    check("BLIND_COMPARISON", "REVIEW", detail, manual=True)
    checks[-1]["evidence_type"] = "model"
    checks[-1]["category"] = "model_comparison"
    overall = "FAIL" if any(c["status"] == "FAIL" for c in checks) else "REVIEW"
    record = {"item_id": item_id, "overall_status": overall, "rule_checks": checks,
              "content_hash": content_hash, "revision": revision, "checker_id": CHECKER_ID,
              "checker_version": CHECKER_VERSION, "evidence_type": "deterministic",
              "blind_evidence": copy.deepcopy(blind_report)}
    # Content identity remains stable; evidence integrity additionally binds the blind result.
    record["evidence_hash"] = hashlib.sha256(json.dumps(_stable(record), ensure_ascii=False,
        sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()
    return record
