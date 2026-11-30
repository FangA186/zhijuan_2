"""Pure version, geometry, binding, and public-question checks for layout flow."""
from __future__ import annotations

import hashlib
import json
from fastapi import HTTPException


def assert_lockable(layout, bindings, header_bindings, material_bindings, *, source_sha256=None, version=None):
    pages = layout.get("pages") or []
    if not pages: raise HTTPException(422, "版式尚无页面证据")
    for page in pages:
        size = page.get("page_size_pt") or {}
        if not size.get("width") or not size.get("height"):
            raise HTTPException(422, f"第{page.get('page')}页纸张物理尺寸无法判断，不能锁定")
        if page.get("physical_page_status") not in {"source_document", "pdf_mediabox", "document_render", "teacher_measured"}:
            raise HTTPException(422, f"第{page.get('page')}页尺寸只是候选，未校准前不能锁定")
        if (page.get("physical_page_status") == "teacher_measured" and page.get("physical_measurement_evidence")
                not in {"identified_standard", "measured_ruler", "source_specification"}):
            raise HTTPException(422, f"第{page.get('page')}页缺少纸张尺寸依据")
        for item in page.get("elements", []):
            review = item.get("reviewed") or {}
            reviewed = (review.get("source_sha256") == source_sha256 and
                review.get("layout_version") == version and review.get("disposition") in {"include", "exclude"})
            if item.get("role") == "excluded":
                if not reviewed or review.get("disposition") != "exclude" or not review.get("exclude_reason"):
                    raise HTTPException(422, "排除区域必须记录逐元素理由")
                continue
            if item.get("role") not in {"question", "answer_space", "fixed", "column"}:
                raise HTTPException(422, "仍有未分类版式元素，不能锁定")
            supported = {"question": {"text", "region"}, "answer_space": {"line", "rect"},
                "fixed": {"text", "line", "rect", "table"}, "column": {"region"}}
            if item.get("type") not in supported[item["role"]]:
                raise HTTPException(422, "存在尚未支持的图片/图表元素，不能锁定")
            if item.get("role") == "fixed" and item.get("handwriting_status") not in {"not_applicable", "print", "printed"}:
                raise HTTPException(422, "固定内容的手写批注状态不明确，不能锁定")
            if item.get("role") in {"question", "answer_space", "fixed", "column"} and (
                    not item.get("bbox") or (item.get("confidence", 0) < .9 and not reviewed)):
                raise HTTPException(422, "题区/固定版式仍缺少可信几何位置，不能锁定")
    refs = [e.get("question_ref") for p in pages for e in p.get("elements", [])
        if e.get("role") == "question" and e.get("question_ref")
        and not str(e.get("content_ref", "")).startswith("material_group:")]
    mapped = [b.get("question_ref") for b in bindings if b.get("structure_question_id")]
    if not refs or len(refs) != len(set(refs)) or sorted(refs) != sorted(mapped):
        raise HTTPException(422, "题区与结构题号未完成一一对应")
    slots = [b.get("template_slot_id") for b in bindings]
    if any(not slot for slot in slots) or len(slots) != len(set(slots)):
        raise HTTPException(422, "已生成题目映射缺失或重复")
    fields = [e.get("content_ref") for p in pages for e in p.get("elements", [])
        if e.get("role") == "fixed" and e.get("content_ref")]
    allowed = {"title", "total_score_x100", "duration_minutes", "student_fields", "grade_label", "subject_label"}
    if sorted(fields) != sorted(b.get("content_ref") for b in header_bindings) or any(
            b.get("structure_field") not in allowed for b in header_bindings):
        raise HTTPException(422, "卷头内容区尚未逐项绑定到新试卷字段")
    refs = [e.get("content_ref") for p in pages for e in p.get("elements", [])
        if e.get("content_ref", "").startswith("material_group:")]
    if sorted(refs) != sorted(b.get("content_ref") for b in material_bindings) or any(
            not b.get("generation_material_group_id") or not b.get("structure_material_group_id")
            for b in material_bindings):
        raise HTTPException(422, "材料组区域尚未完成来源与生成内容映射")


def binding_hash(questions, headers, materials=None):
    packed = json.dumps({"questions": questions, "headers": headers, "materials": materials or []},
        ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(packed.encode()).hexdigest()


def freeze_layout_snapshot(record, structure):
    from services.reference_layout.fidelity_policy import resolve
    policy = resolve(record.get('fidelity_policy'))
    if policy != resolve(record.get('locked_fidelity_policy')):
        raise ValueError('版式保真标准已变化，请重新锁定')
    digest = binding_hash(record.get("question_bindings", []), record.get("header_bindings", []),
                          record.get("material_group_bindings", []))
    if (record.get("status") != "LOCKED" or record.get("version") != record.get("locked_version")
            or record.get("layout_hash") != record.get("locked_layout_hash")
            or record.get("source_sha256") != record.get("locked_source_sha256")
            or digest != record.get("bindings_hash") or digest != record.get("locked_bindings_hash")
            or record.get("structure_version") != (structure or {}).get("version")):
        raise ValueError("版式、原件、绑定或模板结构尚未锁定到当前版本")
    frozen = {key: record[key] for key in ("template_id", "version", "layout_hash", "source_sha256",
        "bindings_hash", "structure_version")}
    if record.get('fidelity_policy'): frozen['fidelity_policy'] = policy
    return frozen


def layout_snapshot_matches(snapshot, record, session_id, job_session_id,
                            structure_version, confirmed_structure_version):
    from services.reference_layout.fidelity_policy import resolve
    if not (resolve((snapshot or {}).get('fidelity_policy')) == resolve(record.get('fidelity_policy')) == resolve(record.get('locked_fidelity_policy'))): return False
    keys = ("template_id", "version", "layout_hash", "source_sha256", "bindings_hash", "structure_version")
    return bool(snapshot and job_session_id == session_id and record.get("status") == "LOCKED"
        and all(record.get(key) == snapshot.get(key) for key in keys)
        and record.get("locked_version") == record.get("version")
        and record.get("locked_layout_hash") == record.get("layout_hash")
        and record.get("locked_source_sha256") == record.get("source_sha256")
        and record.get("locked_bindings_hash") == record.get("bindings_hash")
        and record.get("structure_version") == structure_version == confirmed_structure_version)


def request_hash(payload):
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True,
        separators=(",", ":")).encode()).hexdigest()


def bound_questions(bindings, results):
    rows = {r["slot_id"]: r["candidate"] for r in results}
    questions = []
    for binding in bindings:
        candidate = rows.get(binding.get("template_slot_id"))
        if not isinstance(candidate, dict): raise HTTPException(409, "题区尚未绑定到已生成题目")
        public = candidate.get("public", candidate)
        if public.get("kind") == "material_group" or public.get("children"):
            raise HTTPException(422, "材料组必须绑定独立材料区与子题区，当前题区映射不完整")
        blocks = list(public.get("prompt") or [])
        labels = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        for index, option in enumerate(public.get("options") or []):
            blocks.append({"type": "text", "text": f"\n{labels[index] if index < len(labels) else index + 1}. "})
            blocks.extend(option.get("content") or [])
        if any(not isinstance(block, dict) or block.get("type") != "text" for block in blocks):
            raise HTTPException(422, "生成题含当前版式暂不支持的非文本内容块")
        questions.append({"id": binding["question_ref"], "content": blocks, "answer_space_height_pt": 0})
    return questions


def bound_materials(bindings, results):
    groups = {}
    for row in results:
        public = row.get("candidate", {}).get("public", {})
        group_id = public.get("material_group_id")
        if public.get("kind") == "material_group": group_id = group_id or public.get("local_id")
        if group_id: groups[group_id] = public
    output = {}
    for binding in bindings:
        public = groups.get(binding.get("generation_material_group_id"))
        if not public: raise HTTPException(409, "材料区尚未绑定到已生成材料组")
        blocks = public.get("prompt") or []
        if any(not isinstance(block, dict) or block.get("type") != "text" for block in blocks):
            raise HTTPException(422, "材料组含当前版式暂不支持的非文本内容块")
        output[binding["content_ref"]] = "\n".join(block.get("text", "") for block in blocks)
    return output


def assert_structure_bindings(lock_record, structure, generation=None, results=()):
    questions = {}
    def collect(items):
        for question in items:
            questions[question["id"]] = question
            collect(question.get("children") or [])
    for section in structure.get("sections", []): collect(section.get("questions", []))
    if any(binding.get("structure_question_id") not in questions
            for binding in lock_record.get("question_bindings", [])):
        raise ValueError("题区绑定引用了当前结构之外的题号")
    groups = {item.get("id") for item in structure.get("material_groups", [])}
    if any(binding.get("structure_material_group_id") not in groups
            for binding in lock_record.get("material_group_bindings", [])):
        raise ValueError("材料绑定引用了当前结构之外的材料组")
    if generation:
        from .reference_layout_content import generated_content
        generated_content(generation, results, lock_record, structure)
