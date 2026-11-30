import unittest
from io import BytesIO
from zipfile import ZipFile
from docx import Document

from services.workbench.layout_workflow import binding_hash
from services.workbench.generated_paper import render_generated_artifacts


def _docx_text(data):
    with ZipFile(BytesIO(data)) as archive:
        return archive.read("word/document.xml").decode()


def _structure(labels):
    return {"version": 1, "sections": [{"questions": [
        {"id": "group1", "number_label": "1", "score_x100": 0, "children": [
            {"id": f"q{index}", "number_label": label, "score_x100": 100,
             "answer_space": {"lines": None, "height_mm": None}, "children": []}
            for index, label in enumerate(labels, 1)]}]}]}


def _layout(bindings, *, material=False):
    elements = []
    fields = (("title", "title"), ("grade_label", "grade_label"),
        ("subject_label", "subject_label"), ("score", "total_score_x100"),
        ("duration", "duration_minutes"))
    for index, (content_ref, _) in enumerate(fields):
        elements.append({"id": content_ref, "role": "fixed", "type": "text",
            "content_ref": content_ref, "fixed_text": "OLD_ANSWER_SENTINEL",
            "confidence": 1, "bbox": {"x": 50, "y": 20 + index * 18, "width": 500, "height": 16},
            "style": {"font_size_pt": 11}})
    if material:
        elements.append({"id": "passage", "role": "question", "type": "region",
            "content_ref": "material_group:source-group", "confidence": 1,
            "bbox": {"x": 60, "y": 120, "width": 492, "height": 60}, "style": {"font_size_pt": 12}})
    for index, binding in enumerate(bindings):
        elements.append({"id": binding["question_ref"], "role": "question", "type": "region",
            "question_ref": binding["question_ref"], "confidence": 1,
            "bbox": {"x": 60, "y": 200 + index * 70, "width": 492, "height": 65},
            "style": {"font_size_pt": 12}})
    result = {"status": "LOCKED", "version": 1, "layout_hash": "layout-hash",
        "source_sha256": "source-hash", "structure_version": 1,
        "layout": {"pages": [{"page": 1, "page_size_pt": {"width": 612, "height": 792},
                                "elements": elements}]},
        "header_bindings": [{"content_ref": key, "structure_field": field} for key, field in fields],
        "question_bindings": bindings,
        "material_group_bindings": ([{"content_ref": "material_group:source-group",
            "structure_material_group_id": "source-group", "generation_material_group_id": "mg1"}]
            if material else [])}
    result.update(locked_version=result["version"], locked_layout_hash=result["layout_hash"],
        locked_source_sha256=result["source_sha256"], locked_bindings_hash=binding_hash(
            result["question_bindings"], result["header_bindings"], result["material_group_bindings"]))
    return result


class GeneratedPaperRenderTests(unittest.TestCase):
    def test_material_group_and_public_projection_render_in_bound_source_regions(self):
        refs = [{"question_ref": "source-q1", "structure_question_id": "q1", "template_slot_id": "s1:q1"},
                {"question_ref": "source-q2", "structure_question_id": "q2", "template_slot_id": "s1:q2"}]
        children = [{"local_id": "q01.1", "kind": "single_choice", "order": 1, "template_slot_id": "s1:q1",
            "prompt": [{"type": "text", "text": "第一题"}], "options": [
                {"id": "opt_a", "content": [{"type": "text", "text": "选项甲"}]},
                {"id": "opt_b", "content": [{"type": "text", "text": "选项乙"}]}],
            "score_x100": 100, "answer_space_lines": 0, "children": []},
            {"local_id": "q01.2", "kind": "single_choice", "order": 2, "template_slot_id": "s1:q2",
             "prompt": [{"type": "text", "text": "第二题"}], "options": [],
             "score_x100": 100, "answer_space_lines": 0, "children": []}]
        public = {"local_id": "q01", "kind": "material_group", "prompt": [{"type": "text", "text": "阅读材料"}],
            "options": [], "score_x100": 0, "children": children,
            "answer_space_lines": 0, "section_id": "s1", "order": 1}
        group = {"slot_id": "slot_1", "section_id": "s1", "section_order": 1, "order": 1,
            "kind": "material_group", "template_slot_id": "mg1", "material_group_id": "mg1", "score_x100": 200,
            "status": "REVIEW_REQUIRED", "child_slots": [
                {"kind": "single_choice", "template_slot_id": "s1:q1", "order": 1, "score_x100": 100},
                {"kind": "single_choice", "template_slot_id": "s1:q2", "order": 2, "score_x100": 100}]}
        job = {"status": "COMPLETED", "revision": 1, "slots": [group], "total_slots": 1,
            "completed_slots": 1, "spec_snapshot": {"title": "合成试卷", "grade_label": "九年级",
                "subject_label": "语文", "total_score_x100": 200, "duration_minutes": 90,
                "confirmed_template": {"structure_version": 1},
                "sections": [{"id": "s1", "title": "阅读题", "count": 2, "total_score_x100": 200}]},
            "plan_snapshot": {"slots": [group]}}
        rows = [{"slot_id": "slot_1", "candidate": {"public": public, "private": {
            "answers": [{"solution": "PRIVATE_ANSWER_SENTINEL"}], "listening_script": "PRIVATE_SCRIPT_SENTINEL"}},
            "validation": {"overall_status": "REVIEW"}}]
        structure = _structure(["(1)", "(2)"])
        lock = _layout(refs, material=True)
        artifacts, report = render_generated_artifacts(job, rows, lock, structure)
        student_xml = _docx_text(artifacts[0][3])
        self.assertIn("阅读材料", student_xml)
        self.assertIn("(1)（1分）", student_xml)
        self.assertIn("选项甲", student_xml)
        self.assertNotIn("OLD_ANSWER_SENTINEL", student_xml)
        self.assertNotIn("opt_a", student_xml)
        self.assertNotIn("PRIVATE_ANSWER_SENTINEL", student_xml)
        self.assertNotIn("PRIVATE_SCRIPT_SENTINEL", student_xml)
        self.assertEqual((report["status"], report["accepted"], report["page_count"]), ("FIT", True, 1))
        self.assertEqual(len(artifacts), 2)

    def test_listening_script_remains_teacher_only(self):
        binding = {"question_ref": "source-listen", "structure_question_id": "q1", "template_slot_id": "s1:q1"}
        question = {"local_id": "q01", "kind": "single_choice", "order": 1, "template_slot_id": "s1:q1",
            "section_id": "s1", "prompt": [{"type": "text", "text": "听后选择"}], "options": [
                {"id": "a", "content": [{"type": "text", "text": "是"}]},
                {"id": "b", "content": [{"type": "text", "text": "否"}]}],
            "score_x100": 100, "answer_space_lines": 0, "children": []}
        slot = {"slot_id": "slot_1", "section_id": "s1", "section_order": 1, "section_title": "听力",
            "order": 1, "kind": "single_choice", "template_slot_id": "s1:q1",
            "source_kind": "listening_multiple_choice", "score_x100": 100, "status": "READY"}
        job = {"status": "COMPLETED", "slots": [slot], "total_slots": 1, "completed_slots": 1,
            "spec_snapshot": {"title": "试卷", "grade_label": "九年级", "subject_label": "英语",
                "total_score_x100": 100, "duration_minutes": 40, "confirmed_template": {"structure_version": 1},
                "sections": [{"id": "s1", "title": "听力", "count": 1, "total_score_x100": 100}]},
            "plan_snapshot": {"slots": [slot]}}
        rows = [{"slot_id": "slot_1", "candidate": {"public": question,
            "private": {"answers": [], "listening_script": "TEACHER_SCRIPT_SENTINEL"}},
            "validation": {"overall_status": "REVIEW"}}]
        artifacts, _ = render_generated_artifacts(job, rows, _layout([binding]), _structure(["1."]))
        self.assertNotIn("TEACHER_SCRIPT_SENTINEL", _docx_text(artifacts[0][3]))
        self.assertIn("TEACHER_SCRIPT_SENTINEL", _docx_text(artifacts[2][3]))
        self.assertEqual([item[0] for item in artifacts],
            ["student", "student", "teacher_listening", "teacher_listening"])


if __name__ == "__main__": unittest.main()
