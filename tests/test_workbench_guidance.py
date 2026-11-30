"""Tests for workbench session guidance and moral education components."""
from __future__ import annotations

import unittest
from services.workbench.drawing import draw_scene
from services.workbench.guidance import derive_session_guidance
from services.workbench.paper_rendering import render_block
from docx import Document


class WorkbenchGuidanceTests(unittest.TestCase):
    def test_drawing_scenes_produce_valid_png_and_neutral_alt(self):
        for scene in ("campus", "family", "community", "public"):
            png_bytes, sha256, alt = draw_scene(scene)
            self.assertTrue(png_bytes.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertEqual(len(sha256), 64)
            self.assertIn("黑白简笔画", alt)
            self.assertNotIn("正确", alt)
            self.assertNotIn("错误", alt)

    def test_derive_guidance_when_parsing(self):
        data = {
            "session_id": "test-s1",
            "files": [{"kind": "original"}],
            "state": {},
            "messages": [{"role": "user", "text": "出一份类似试卷"}],
        }
        task = {"status": "RUNNING", "stage": "parsing"}
        guidance = derive_session_guidance(data, spec=None, task=task, workflow=None)
        self.assertIsNotNone(guidance)
        self.assertEqual(guidance["stage"], "parsing")
        self.assertEqual(guidance["status_label"], "参考卷解析中")
        self.assertTrue(guidance["initial_intent"])

    def test_derived_scores_are_disclosed_as_review_reason(self):
        structure = {"template_id": "t-1", "version": 1,
                     "header": {"title": "卷", "total_score_x100": 10000, "duration_minutes": 90},
                     "sections": [], "unresolved": []}
        data = {"session_id": "test-s4", "files": [{"kind": "original"}],
                "state": {"structure": structure}, "messages": []}
        workflow = {"stage": "specification", "score_derivation": [
            {"section": "二、非选择题", "count": 9, "total_x100": 5200, "rule": "EQUAL_SPLIT_REMAINDER_LAST"}]}
        guidance = derive_session_guidance(data, spec=None, task=None, workflow=workflow)
        self.assertTrue(any("均分推定" in reason for reason in guidance["blocking_reasons"]))

    def test_analysis_version_upload_is_called_out(self):
        data = {"session_id": "test-s3", "files": [{"kind": "original", "name": "某校期中卷（解析版）.docx"}],
                "state": {}, "messages": []}
        guidance = derive_session_guidance(data, spec=None, task=None, workflow=None)
        self.assertTrue(any("解析/答案版" in reason for reason in guidance["blocking_reasons"]))

    def test_derive_guidance_when_parsed_ready_for_input(self):
        structure = {
            "template_id": "t-1", "version": 1,
            "header": {"title": "道法七上期中卷", "total_score_x100": 10000, "duration_minutes": 90, "source_region": "杭州"},
            "sections": [
                {"id": "sec-1", "title": "一、选择题", "questions": [
                    {"id": f"q-{i}", "kind": "single_choice", "score_x100": 200, "children": []} for i in range(10)
                ]},
                {"id": "sec-2", "title": "二、判断说理", "questions": [
                    {"id": f"q-j-{i}", "kind": "short_answer", "score_x100": 300, "children": []} for i in range(5)
                ]},
            ],
            "unresolved": [],
        }
        data = {
            "session_id": "test-s2",
            "files": [{"kind": "original"}],
            "state": {"structure": structure, "initial_intent": True},
            "messages": [],
        }
        task = {"status": "COMPLETED", "stage": "parsing"}
        guidance = derive_session_guidance(data, spec=None, task=task, workflow=None)
        self.assertEqual(guidance["stage"], "ready_for_input")
        self.assertEqual(guidance["status_label"], "待补充要求")
        self.assertEqual(guidance["template_summary"]["question_count"], 15)
        self.assertEqual(guidance["template_summary"]["total_score_x100"], 10000)
        self.assertEqual(guidance["template_summary"]["duration_minutes"], 90)
        self.assertIn("年级", guidance["missing_fields"])

    def test_paper_rendering_with_asset_and_matching(self):
        doc = Document()
        render_block(doc, {"type": "text", "text": "普通题干文本"})
        png_bytes, _, alt = draw_scene("campus")
        render_block(doc, {"type": "asset", "content_bytes": png_bytes, "alt_text": alt})
        render_block(doc, {
            "type": "matching_table",
            "left_items": ["友谊的天空", "学习新天地"],
            "right_items": ["初中学习新起点", "学会与朋友交往"],
        })
        self.assertTrue(len(doc.paragraphs) >= 2)
        self.assertEqual(len(doc.tables), 1)
        self.assertEqual(len(doc.tables[0].rows), 2)


if __name__ == "__main__":
    unittest.main()
