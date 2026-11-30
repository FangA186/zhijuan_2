"""Suggest only exact source-label and confirmed-plan bindings."""
import re


def _label_key(value):
    return re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]", "", str(value or "")).replace("第", "").replace("题", "").lower()


def _plan_slots(rows):
    result = {}
    def visit(items):
        for item in items or []:
            children = item.get("child_slots") or []
            if children:
                visit(children)
            elif item.get("template_slot_id"):
                result[item["template_slot_id"]] = item
    visit(rows)
    return result


def suggestions(layout_record, structure, generation):
    if not isinstance(structure, dict) or not isinstance(generation, dict): return {}
    try:
        from .template_binding import _leaves, project_structure
        projected, issues = project_structure(structure)
    except (KeyError, TypeError, ValueError): return {}
    if any(item.get("blocking") for item in issues): return {}
    actual = _plan_slots((generation.get("plan_snapshot") or {}).get("slots")
                         or (generation.get("skeleton") or {}).get("slots") or [])
    question_slots = {}
    for source_section, target_section in zip(structure.get("sections", []), projected.get("sections", [])):
        questions = [leaf[0] for question in source_section.get("questions", []) for leaf in _leaves(question)]
        slots = target_section.get("slots") or []
        if len(questions) != len(slots): return {}
        for question, expected in zip(questions, slots):
            slot_id = expected.get("slot_id")
            plan_slot = actual.get(slot_id)
            if not plan_slot or plan_slot.get("kind") != expected.get("question_type") or plan_slot.get("score_x100") != expected.get("score_x100"):
                return {}
            question_slots[question["id"]] = (slot_id, question.get("number_label"))
    refs = {}
    for page in (layout_record.get("layout") or {}).get("pages", []):
        for element in page.get("elements", []):
            ref, label = element.get("question_ref"), element.get("number_label_candidate")
            if ref and label: refs.setdefault(ref, set()).add(str(label))
    labels = {}
    for question_id, (_, label) in question_slots.items():
        labels.setdefault(_label_key(label), []).append(question_id)
    result = {}
    for ref, candidates in refs.items():
        if len(candidates) != 1: continue
        source_label = next(iter(candidates)); matches = labels.get(_label_key(source_label), [])
        if len(matches) != 1: continue
        question_id = matches[0]; slot_id, target_label = question_slots[question_id]
        result[ref] = {"structure_question_id": question_id, "template_slot_id": slot_id,
            "source_label": source_label, "structure_label": target_label}
    return result
