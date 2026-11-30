"""Structure/slot/label mapping and material-group derivation for reference layouts.

Pure helpers binding confirmed plan slots to structure questions through the projection
convention slot_id == f'{section_id}:slot:{leaf_order}', validated by kind and score;
unverifiable slots are reported instead of being forced onto a question.
"""
from __future__ import annotations

import re

_SUB_FIELD = re.compile(r"^[（(]\d{1,2}[）)]$")
_SLOT_ID = re.compile(r"^(.+):slot:(\d+)$")
_DIGIT_LABEL = re.compile(r"^\d{1,2}$")


def is_sub_label(label):
    return bool(_SUB_FIELD.match(str(label or "").strip()))


def label_digits(label):
    digits = re.sub(r"[^0-9]", "", str(label or ""))
    return digits if digits and _DIGIT_LABEL.match(digits) else None


def _leaves_of(question):
    children = question.get("children") or []
    if children:
        for child in children: yield from _leaves_of(child)
    else: yield question


def structure_index(structure):
    """Return ({section_id: section}, [(section, question, parent)], {question_id: parent})."""
    sections, rows, parents = {}, [], {}
    for section in structure.get("sections", []):
        sections[section.get("id")] = section
        stack = [(question, None) for question in section.get("questions", [])]
        while stack:
            question, parent = stack.pop(0)
            rows.append((section, question, parent))
            parents[question.get("id")] = parent
            stack[:0] = [(child, question) for child in question.get("children") or []]
    return sections, rows, parents


def structure_label_maps(rows):
    """Digit-keyed label maps over all structure questions: main labels and (N) sub labels."""
    main_labels, sub_labels = {}, {}
    for _, question, _ in rows:
        label = str(question.get("number_label") or "")
        digits = label_digits(label)
        if not digits: continue
        target = sub_labels if is_sub_label(label) else main_labels
        target.setdefault(digits, []).append(question)
    return main_labels, sub_labels


def _kind_matches(plan_kind, question):
    if not plan_kind or not question.get("kind") or plan_kind == question["kind"]: return True
    try:
        from services.workbench.template_binding import _SOURCE_KIND_MAP
    except ImportError: return False
    return _SOURCE_KIND_MAP.get(question["kind"]) == plan_kind


def leaf_plan_slots(plan_slots):
    rows = {}
    def visit(items):
        for item in items or []:
            children = item.get("child_slots") or []
            if children: visit(children)
            elif item.get("template_slot_id"): rows[item["template_slot_id"]] = item
    visit(plan_slots)
    return rows


def slot_question_map(structure, plan_slots, unresolved):
    """Map leaf template_slot_id -> (structure question, plan row); gaps go to unresolved."""
    sections, _, _ = structure_index(structure)
    mapped = {}
    for slot_id, row in sorted(leaf_plan_slots(plan_slots).items()):
        match = _SLOT_ID.match(slot_id)
        section = sections.get(match.group(1)) if match else None
        leaves = [leaf for q in section.get("questions", []) for leaf in _leaves_of(q)] if section else []
        index = int(match.group(2)) - 1 if match else -1
        question = leaves[index] if 0 <= index < len(leaves) else None
        gap = {"template_slot_id": slot_id, "structure_question_id": question.get("id") if question else None}
        if question is None:
            gap.update(reason="slot_position_unmapped", detail=f"槽位 {slot_id} 无法对应结构小节的叶子题（小节或序号缺失）")
        elif not _kind_matches(row.get("kind"), question):
            gap.update(reason="slot_kind_mismatch", detail=f"槽位题型 {row.get('kind')} 与结构题型 {question.get('kind')} 不一致")
        elif (row.get("score_x100") is not None and question.get("score_x100") is not None
              and row["score_x100"] != question["score_x100"]):
            gap.update(reason="slot_score_mismatch", detail=f"槽位分值 {row.get('score_x100')} 与结构分值 {question.get('score_x100')} 不一致")
        else:
            mapped[slot_id] = (question, row); continue
        unresolved.append(gap)
    return mapped


def adopt_suggestions(binding_suggestions, by_ref, slot_questions, known_questions,
                      anchors, bound_slots, unresolved_slots):
    """Adopt shipped binding suggestions verbatim when every reference checks out."""
    for ref, suggestion in sorted((binding_suggestions or {}).items()):
        suggestion = suggestion or {}
        element, slot_id = by_ref.get(ref), suggestion.get("template_slot_id")
        verifiable = element is not None and slot_id in slot_questions and suggestion.get("structure_question_id") in known_questions
        if not verifiable or slot_id in bound_slots:
            if slot_id and slot_id not in bound_slots:
                unresolved_slots.append({"template_slot_id": slot_id, "reason": "suggestion_unverifiable",
                    "detail": "建议引用的元素或结构题不在当前快照中，未采用",
                    "structure_question_id": suggestion.get("structure_question_id")})
            continue
        question_id = suggestion["structure_question_id"]
        anchors[element["id"]] = {"ref": ref, "slot_id": slot_id, "question_id": question_id}
        bound_slots[slot_id] = {"question_ref": ref, "structure_question_id": question_id,
            "template_slot_id": slot_id, "evidence": "binding_suggestions"}


def main_label_candidates(sequence, anchors, furniture, heading_start, main_labels,
                          unresolved_elements, unknown_ids):
    """Group printed main-label lines by (digits, question); ambiguity never binds."""
    candidates = {}
    for index, (page, element) in enumerate(sequence):
        element_id = element.get("id")
        candidate = str(element.get("number_label_candidate") or "").strip()
        if element_id in anchors or furniture.get(element_id) or is_sub_label(candidate): continue
        if heading_start is not None and index < heading_start: continue
        if not _DIGIT_LABEL.match(candidate): continue
        matches = main_labels.get(candidate) or []
        if len(matches) != 1:
            unknown_ids.add(element_id)
            unresolved_elements.append({"element_id": element_id, "page": page.get("page"),
                "reason": "label_without_unique_question", "text": (element.get("text") or "")[:40],
                "detail": f"元素题号 {candidate} 无法唯一对应结构题号（匹配 {len(matches)} 个）"})
            continue
        candidates.setdefault((candidate, matches[0]["id"]), []).append(element)
    return candidates


def derive_material_groups(bound_slots, slot_questions, parents, rows):
    """Map confirmed composite groups to (content_ref, structure id, generation id) proposals."""
    material_bindings, unresolved_groups = [], []
    for slot_id, binding in sorted(bound_slots.items()):
        question = slot_questions[slot_id][0]
        parent = parents.get(question.get("id")) or question
        group_id = parent.get("material_group_id")
        if not group_id: continue
        generation_id = slot_questions[slot_id][1].get("material_group_id")
        entry = next((item for item in material_bindings if item["structure_material_group_id"] == group_id), None)
        if entry is None:
            material_bindings.append({"content_ref": f"material_group:{group_id}",
                "structure_material_group_id": group_id, "generation_material_group_id": generation_id,
                "evidence": f"composite_parent:{parent.get('id')}"})
        elif generation_id and entry["generation_material_group_id"] != generation_id:
            entry["generation_material_group_id"] = None
    for entry in material_bindings:
        if entry["generation_material_group_id"] is None:
            unresolved_groups.append({"structure_material_group_id": entry["structure_material_group_id"],
                "reason": "material_group_unmapped",
                "detail": f"材料组 {entry['structure_material_group_id']} 的生成侧编号冲突或缺失，无法自动映射"})
    return material_bindings, unresolved_groups


def material_region_elements(bound_slots, anchors, slot_questions, parents, rows):
    """Composite-parent anchor rows that carry the shared-material region content."""
    regions, by_question = [], {}
    for element_id, entry in anchors.items():
        by_question.setdefault(entry["question_id"], element_id)
    for slot_id, binding in sorted(bound_slots.items()):
        question = slot_questions[slot_id][0]
        parent = parents.get(question.get("id")) or question
        group_id = parent.get("material_group_id")
        if not group_id or parent.get("id") not in by_question: continue
        if any(row["parent_id"] == parent.get("id") for row in regions): continue
        element_id = by_question[parent.get("id")]
        regions.append({"element_id": element_id, "question_ref": anchors[element_id]["ref"],
            "parent_id": parent.get("id"), "proposed_content_ref": f"material_group:{group_id}",
            "note": "材料区标题/内容行以父题 ref 归组；apply_candidate_review 不注入 content_ref，锁定前需显式补材料绑定或改为排除"})
    return regions
