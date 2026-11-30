"""Deterministic, validated expansion of one canonical ExamSpec into leaf slots."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


from .topic_scope import choose_topic, scoped_section_topics
from services.exam.english_constraints import english_slot_instruction, english_topic_choices, is_english
from .rules import resolve_answer_space_lines, resolve_cognitive_target


class BlueprintGenerator:
    @staticmethod
    def generate(
        spec: dict[str, Any],
        exam_id: str = "current",
        plan_id: str | None = None,
        revision: int = 1,
        spec_revision: int = 1,
        material_id: str | None = None,
        template_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        from services.exam.spec_validation import validate_spec
        validate_spec(spec, require_scope_confirmation=True)
        scope = spec["taught_scope"]
        excluded = scope["excluded_topics"]
        slots: list[dict[str, Any]] = []
        topic_counts, chapter_counts = {}, {}
        if template_context:
            from .template_slots import build_template_slots
            slots = build_template_slots(spec, template_context["structure"])
            curriculum_match = template_context.get("template_policy", {}).get("curriculum_match", {})
            curriculum_match = {**curriculum_match,
                "source_match": template_context.get("template_match", {})}
            for slot in slots:
                slot["template_curriculum_match"] = curriculum_match
        for section in ([] if template_context else spec["sections"]):
            topics = english_topic_choices(spec, section) if is_english(spec) else scoped_section_topics(section, scope)
            item_scores = section.get("item_scores_x100") or []
            for index in range(section["count"]):
                order = len(slots) + 1
                topic = choose_topic(topics, topic_counts, chapter_counts)
                kind = section["question_type"]
                slot = {
                    "slot_id": f"slot_{order:03d}",
                    "order": order,
                    "section_id": section["id"],
                    "kind": kind,
                    "target_topic": topic,
                    "knowledge_ids": [topic],
                    "objective": resolve_cognitive_target(kind, index, section["count"], spec.get('subject_label') or spec.get('subject_code', '')),
                    "cognitive_target": resolve_cognitive_target(kind, index, section["count"], spec.get('subject_label') or spec.get('subject_code', '')),
                    "constraints": [*scope["permitted_methods"], *[f"排除：{item}" for item in excluded]],
                    "score_x100": item_scores[index] if len(item_scores) == section["count"] else section["score_each_x100"],
                    "answer_space_lines": resolve_answer_space_lines(kind),
                    "material_group_id": None,
                    "parent_slot_id": None,
                    "status": "PENDING",
                }
                slot['constraints'].append('围绕指定target_topic命题，不得改用教材中的其他考点。')
                if is_english(spec):
                    slot['constraints'].append(english_slot_instruction(spec))
                if topic_counts[topic] > 1:
                    slot['constraints'].append(f'本考点在本卷第{topic_counts[topic]}次出现，须改变条件与解题任务，不能仅换数字。')
                if material_id:
                    slot["material_id"] = material_id
                slots.append(slot)

        if sum(slot["score_x100"] for slot in slots) != spec["total_score_x100"]:
            raise ValueError("blueprint slot scores do not equal total_score_x100")
        # Largest remainder gives the nearest possible integer slot counts; ties are stable.
        count = len(slots)
        distribution = spec["difficulty_distribution"]
        levels = ("basic", "medium", "advanced")
        targets = {level: count * distribution[level] / 100 for level in levels}
        quotas = {level: int(targets[level]) for level in levels}
        for level in sorted(levels, key=lambda item: (-(targets[item] - quotas[item]), levels.index(item)))[: count - sum(quotas.values())]:
            quotas[level] += 1
        difficulty_order = [level for level in levels for _ in range(quotas[level])]
        for slot, level in zip(slots, difficulty_order, strict=True):
            slot["estimated_difficulty"] = level

        frozen_spec = json.loads(json.dumps(spec, ensure_ascii=False, sort_keys=True))
        fingerprint = {
            "exam_id": exam_id,
            "spec_revision": spec_revision,
            "plan_revision": revision,
            "spec": frozen_spec,
            "slots": slots,
            **({"template_snapshot": template_context} if template_context else {}),
        }
        plan_hash = hashlib.sha256(json.dumps(fingerprint, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        return {
            "exam_id": exam_id,
            "plan_id": plan_id or f"plan_{uuid4().hex}",
            "spec_revision": spec_revision,
            "plan_revision": revision,
            "plan_hash": plan_hash,
            "revision": revision,
            "confirmed": False,
            "confirmed_by": None,
            "confirmed_at": None,
            "slots": slots,
            "total_score_x100": spec["total_score_x100"],
            "difficulty_distribution": quotas,
            "canonical_spec": frozen_spec,
            **({"template_snapshot": template_context} if template_context else {}),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
