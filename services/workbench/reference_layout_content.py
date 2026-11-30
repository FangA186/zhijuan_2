"""Map public exam content onto explicit source-question bindings."""
from __future__ import annotations


def _text(blocks):
    values = []
    for block in blocks or []:
        kind = block.get("type")
        if kind == "text": values.append(block.get("text", ""))
        elif kind == "math": values.append(f"${block.get('latex', '')}$")
        else: raise ValueError(f"模板渲染暂不支持题目内容块：{kind}")
    return "".join(values)


def _question_text(question, number_label=None):
    chunks = []
    score = question.get("score_x100", 0)
    if number_label is not None:
        chunks.append(f"{number_label}（{score / 100:g}分）\n")
    chunks.append(_text(question.get("prompt")))
    for index, option in enumerate(question.get("options", [])):
        label = chr(65 + index) if index < 26 else str(index + 1)
        chunks.append(f"\n{label}. {_text(option.get('content'))}")
    return "".join(chunks)


def _header_value(values, field, *, blank=False):
    value = values.get(field)
    if value is None: return "待确认" if blank else ""
    if field == "total_score_x100": return f"{value / 100:g}"
    return value


def _leaves(question):
    children = question.get("children") or []
    if children:
        for child in children: yield from _leaves(child)
    else:
        yield question


def generated_content(job, rows, lock_record, structure):
    """Create renderer inputs from candidate.public only; never read private output."""
    spec = job.get("spec_snapshot") or {}
    confirmed = spec.get("confirmed_template") or {}
    if (lock_record.get("structure_version") is not None and
            confirmed.get("structure_version") != lock_record["structure_version"]):
        raise ValueError("锁定版式对应的结构版本已变化")
    by_slot = {row["slot_id"]: row["candidate"]["public"] for row in rows}
    slots = {slot["slot_id"]: slot for slot in (job.get("plan_snapshot", {}).get("slots") or [])}
    structure_questions = {}
    def add_questions(question):
        structure_questions[question["id"]] = question
        for child in question.get("children", []): add_questions(child)
    for section in structure.get("sections", []):
        for question in section.get("questions", []): add_questions(question)
    by_template_id = {}
    group_text = {}
    for slot_id, question in by_slot.items():
        slot = slots[slot_id]
        group_id = slot.get("material_group_id")
        if question.get("kind") == "material_group":
            child_slots = slot.get("child_slots") or []
            for index, child in enumerate(_leaves(question)):
                expected = child_slots[index] if index < len(child_slots) else {}
                template_id = child.get("template_slot_id") or expected.get("template_slot_id")
                if template_id:
                    by_template_id[template_id] = {"question": child,
                        "answer_space_lines": child.get("answer_space_lines", 0)}
            if group_id: group_text[group_id] = _text(question.get("prompt"))
        else:
            template_id = slot.get("template_slot_id") or question.get("template_slot_id")
            if template_id:
                by_template_id[template_id] = {"question": question,
                    "answer_space_lines": question.get("answer_space_lines", 0)}
    bindings = lock_record.get("question_bindings", [])
    mapped = {}
    for binding in bindings:
        ref, template_id = binding.get("question_ref"), binding.get("template_slot_id")
        if not ref or not template_id or template_id in mapped.values():
            raise ValueError("锁定版题目绑定缺失或重复")
        if template_id not in by_template_id: raise ValueError("生成结果缺少锁定模板绑定的题目")
        source = structure_questions.get(binding.get("structure_question_id"))
        if not source or not source.get("number_label"):
            raise ValueError("锁定版题区缺少原始题号映射")
        mapped[ref] = template_id
    if set(mapped.values()) != set(by_template_id):
        raise ValueError("锁定版题目绑定与生成槽位不一致")
    questions = []
    for binding in bindings:
        template_id = binding["template_slot_id"]
        question = by_template_id[template_id]
        source = structure_questions[binding["structure_question_id"]]
        questions.append({"id": binding["question_ref"], "text": _question_text(
            question["question"], source["number_label"]),
            "answer_space_lines": question["answer_space_lines"]})
    materials = {}
    for binding in lock_record.get("material_group_bindings", []):
        ref, group_id = binding.get("content_ref"), binding.get("generation_material_group_id")
        if not ref or not group_id or ref in materials or group_id not in group_text:
            raise ValueError("锁定版共享材料绑定缺失、重复或无对应生成材料")
        materials[ref] = group_text[group_id]
    values = {key: spec[key] for key in ("title", "grade_label", "subject_label",
        "total_score_x100", "duration_minutes") if key in spec}
    fields = {binding["content_ref"]: _header_value(values, binding["structure_field"])
              for binding in lock_record.get("header_bindings", [])
              if binding.get("content_ref") and binding.get("structure_field") in values}
    return {"questions": questions, "fields": fields, "materials": materials,
            "require_complete_fields": True}


def blank_content(structure, lock_record, *, preview=False):
    if (lock_record.get("structure_version") is not None
            and lock_record["structure_version"] != structure.get("version")):
        raise ValueError("锁定版式对应的结构版本已变化")
    by_id = {}
    def visit(question):
        by_id[question["id"]] = question
        for child in question.get("children", []): visit(child)
    for section in structure["sections"]:
        for question in section["questions"]: visit(question)
    bindings = lock_record.get("question_bindings", [])
    mapped = {}
    for binding in bindings:
        ref, question_id = binding.get("question_ref"), binding.get("structure_question_id")
        if not ref or not question_id or ref in mapped or question_id not in by_id:
            raise ValueError("锁定版题目绑定缺失、重复或不属于当前结构")
        mapped[ref] = by_id[question_id]
    if not mapped and not preview:
        raise ValueError("锁定版没有题目区域绑定")
    questions = []
    for ref, question in mapped.items():
        score = question.get("score_x100")
        text = f"{question['number_label']}（{score / 100:g}分）" if score is not None else question["number_label"]
        space = question.get("answer_space") or {}
        questions.append({"id": ref, "text": text,
            "answer_space_height_pt": max((space.get("lines") or 0) * 18,
                                           (space.get("height_mm") or 0) * 2.83465)})
    header = structure["header"]
    fields = {binding["content_ref"]: _header_value(header, binding["structure_field"], blank=True)
              for binding in lock_record.get("header_bindings", [])
              if binding.get("content_ref") and binding.get("structure_field") in header}
    return {"questions": questions, "fields": fields, "materials": {},
            "require_complete_questions": not preview, "require_complete_fields": not preview}
