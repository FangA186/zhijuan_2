from services.workbench.structures import validate_structure


def test_accepts_unknown_scores_and_rejects_answer_content():
    base = {"schema_version": 1, "template_id": "t1", "version": 1,
            "header": {"title": "卷", "total_score_x100": None, "duration_minutes": None,
                       "student_fields": [], "source_region": None},
            "layout": {"paper_size": "A4", "columns": 1, "font_size_pt": 12},
            "sections": [{"id": "s1", "title": "第一部分", "score_x100": None,
            "questions": [{"id": "q1", "number_label": "1", "kind": None,
                "score_x100": None, "source_pages": [],
                "answer_space": {"lines": None, "height_mm": None}, "children": []}]}],
            "material_groups": [], "unresolved": []}
    assert validate_structure(base) is base
    try:
        validate_structure({**base, "answer": "x"})
    except ValueError as error:
        # The contract rejects the field at schema level (additionalProperties)
        # before the allowlist walk; either rejection is a hard failure.
        assert "禁止保存" in str(error) or "schema invalid" in str(error)
    else:
        raise AssertionError("答案字段必须拒绝")


def test_empty_sections_fail_with_actionable_code():
    base = {"schema_version": 1, "template_id": "t1", "version": 1,
            "header": {"title": "卷", "total_score_x100": None, "duration_minutes": None,
                       "student_fields": [], "source_region": None},
            "layout": {"paper_size": "A4", "columns": 1, "font_size_pt": 12},
            "sections": [], "material_groups": [], "unresolved": []}
    try:
        validate_structure(base)
    except ValueError as error:
        assert getattr(error, "diagnostic_code", "") == "EMPTY_SECTIONS"
        assert "未包含任何大题或试题" in str(error)
    else:
        raise AssertionError("空结构必须拒绝")
