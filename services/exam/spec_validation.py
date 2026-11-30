"""Validation at the ExamSpec trust boundary, before planning or model work."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from .english_constraints import is_english, validate_english_constraints


SCHEMA_PATH = Path(__file__).resolve().parents[2] / "contracts" / "exam-spec.schema.json"
VALIDATOR = Draft202012Validator(json.loads(SCHEMA_PATH.read_text(encoding="utf-8")))
STAGE_YEARS = {"primary": range(1, 7), "junior": range(1, 4), "senior": range(1, 4)}


def _is_chinese(spec: dict[str, Any]) -> bool:
    return "语文" in spec.get("subject_label", "") or spec.get("subject_code", "").lower() in {"chinese", "zh"}


def _section_score(section: dict[str, Any]) -> int:
    count, each = section["count"], section["score_each_x100"]
    scores = section.get("item_scores_x100")
    if scores is None:
        total = count * each
    else:
        if len(scores) != count:
            raise ValueError(f"sections.{section['id']}.item_scores_x100 length must equal count")
        total = sum(scores)
        declared = section.get("total_score_x100", total)
        if declared != total:
            raise ValueError(f"sections.{section['id']}.item_scores_x100 does not equal total_score_x100")
    if section.get("total_score_x100", total) != total:
        raise ValueError(f"sections.{section['id']}.score does not equal total_score_x100")
    return total


def validate_spec(spec: dict[str, Any], capabilities: dict[str, Any] | None = None, *, require_scope_confirmation: bool = False) -> None:
    """Reject invalid or unsupported requests; no implicit score correction."""
    errors = sorted(VALIDATOR.iter_errors(spec), key=lambda error: (list(map(str, error.path)), error.message))
    if errors:
        error = errors[0]
        location = ".".join(map(str, error.path)) or "spec"
        raise ValueError(f"{location}: {error.message}")

    if spec.get('curriculum_selection'):
        from services.workbench.curriculum_selection import validate_saved
        validate_saved(spec['curriculum_selection'])
        selection = spec['curriculum_selection']
        primary = selection['textbooks'][0]
        expected = {'material_id': primary['material_id'], 'textbook': primary['title'],
                    'subject_label': primary['dims'].get('zxxxk', {}).get('name', ''),
                    'grade_label': primary['dims'].get('zxxnj', {}).get('name', ''),
                    'module': primary['dims'].get('zxxcc', {}).get('name', '')}
        if any(spec.get(key) != value for key, value in expected.items()):
            raise ValueError('考试对象教材与多教材快照不一致')
        allowed = set(selection['allowed_leaf_ids'])
        topics = spec['taught_scope']['topics']
        if set(topics) != allowed or len(topics) != len(allowed):
            raise ValueError('命题范围必须完整保留已勾选的教材章节')
        if not set(spec['taught_scope']['excluded_topics']) <= allowed:
            raise ValueError('排除范围引用了未选择的目录身份')
    if spec["stage_year"] not in STAGE_YEARS[spec["stage"]]:
        raise ValueError("stage_year does not belong to stage")
    if require_scope_confirmation and not spec["taught_scope"]["scope_confirmed"]:
        raise ValueError("taught_scope.scope_confirmed must be true before saving a generation-ready specification")
    if any(not material["rights_confirmed"] for material in spec.get("provided_materials", [])):
        raise ValueError("provided_materials rights must be confirmed")
    chinese = _is_chinese(spec)
    english = is_english(spec)
    if spec.get('listening_config') is not None and not english:
        raise ValueError("listening_config 仅适用于英语听力试卷")
    if english and isinstance(spec.get("english_constraints"), dict):
        validate_english_constraints(spec, spec.get("english_constraints"))
    if not chinese and not english and not spec["taught_scope"]["topics"]:
        raise ValueError("taught_scope.topics must select at least one topic")
    excluded = set(spec["taught_scope"]["excluded_topics"])
    if excluded.intersection(spec["taught_scope"]["topics"]):
        raise ValueError("taught_scope.topics overlaps excluded_topics")
    if sum(spec["difficulty_distribution"].values()) != 100:
        raise ValueError("difficulty_distribution must total 100")
    section_ids = [section["id"] for section in spec["sections"]]
    if len(section_ids) != len(set(section_ids)):
        raise ValueError("sections.id must be unique")
    actual = sum(_section_score(section) for section in spec["sections"])
    if actual != spec["total_score_x100"]:
        raise ValueError(f"sections score {actual} does not equal total_score_x100 {spec['total_score_x100']}")
    partial = spec.get("multiple_choice_partial_score_x100", 0)
    for section in spec["sections"]:
        if not chinese and not english and not section["topics"]:
            raise ValueError(f"sections.{section['id']}.topics must select at least one topic")
        if section["question_type"] == "multiple_choice" and partial >= section["score_each_x100"]:
            raise ValueError("多选题少选得分必须小于每题满分")
        if section["question_type"] == "multiple_choice" and any(
                partial >= score for score in section.get("item_scores_x100", [])):
            raise ValueError("多选题少选得分必须小于每道题的分值")
        if excluded.intersection(section["topics"]):
            raise ValueError(f"sections.{section['id']}.topics includes an excluded topic")

    if capabilities is not None:
        entries = capabilities.get("entries", [])
        for section in spec["sections"]:
            matching = [entry for entry in entries if (entry.get("stage"), entry.get("subject_code"), entry.get("question_type")) == (spec["stage"], spec["subject_code"], section["question_type"])]
            if not matching or any(entry.get("generation") != "READY" for entry in matching):
                raise ValueError(f"unsupported capability: {spec['stage']}/{spec['subject_code']}/{section['question_type']}")
