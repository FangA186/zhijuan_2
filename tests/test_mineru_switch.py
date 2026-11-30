from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch, Mock
from services.template_documents.parser_selection import (
    bundle_parser,
    configured_parser,
    create_upload_with_parser,
)
from services.template_documents.mineru.runner import VERSION
from services.workbench.mineru_outline import layout_outline


class MineruSwitchTests(TestCase):
    def test_engine_frozen_at_admission_without_changing_source_or_old_reader(self):
        import os

        for configured, expected in [("mineru", VERSION), ("legacy", "legacy")]:
            snapshot, job = {"source_revision": "r"}, {"job_id": "j"}
            with patch.dict(os.environ, ZHIJUAN_DOCUMENT_PARSER=configured):
                create_upload_with_parser(Mock(), snapshot, {}, job)
            self.assertEqual(snapshot["file_parser"], expected)
            self.assertEqual(job["file_parser"], expected)
            self.assertEqual(job["job_id"], "j")
        self.assertNotEqual(bundle_parser(VERSION), bundle_parser("legacy"))
        with patch.dict(os.environ, ZHIJUAN_DOCUMENT_PARSER="oops"), self.assertRaises(ValueError):
            configured_parser()

    def test_review_requires_primary_evidence_and_no_usable_questions(self):
        job = {"file_parser": VERSION, "template_id": "t", "source_revision": "rev"}
        source = {
            "file_parser": VERSION,
            "complete": True,
            "segments": [{"kind": "text", "mineru_type": "text", "text": "第一部分 阅读"}],
        }
        value = {
            "schema_version": 1,
            "template_id": "t",
            "version": 1,
            "native_binding_proposal": None,
            "header": {
                "title": "试卷",
                "total_score_x100": None,
                "duration_minutes": None,
                "student_fields": [],
                "source_region": None,
            },
            "layout": {"paper_size": None, "columns": None, "font_size_pt": None},
            "sections": [{"id": "s1", "title": "第一部分 阅读", "score_x100": None, "questions": []}],
            "material_groups": [],
            "unresolved": [],
        }
        result = SimpleNamespace(
            status="FAILED", error_code="HERMES_OUTPUT_INVALID:TemplateStructureV1:ValueError", payload=value
        )
        self.assertEqual(layout_outline(job, source, result)["headings"], ["第一部分 阅读"])
        source["segments"][0]["context_only"] = True
        self.assertIsNone(layout_outline(job, source, result))
        source["segments"][0].pop("context_only")
        result.status = "UNKNOWN"
        self.assertIsNone(layout_outline(job, source, result))
        result.status = "FAILED"
        value["sections"][0]["title"] = "缺少来源的标题"
        self.assertIsNone(layout_outline(job, source, result))

    def test_supplementary_text_is_complete_and_bound_to_its_original(self):
        from services.requirements.mineru_sources import extracted_text, figure_previews

        source = dict(asset_id="a", sha256="hash", role="original")
        row = dict(
            asset_id="a",
            kind="text",
            mineru_type="text",
            supplementary=True,
            context_only=True,
            text="完整要求",
        )
        group = dict(
            source_purpose="supplementary",
            asset_id="a",
            source_sha256="hash",
            assets=[source, dict(asset_id="p", role="page_preview")],
            segments=[row],
            preview_pages=[dict(page=1, preview_asset_id="p")],
        )
        self.assertEqual(extracted_text(group, source), "完整要求")
        group["segments"].append(dict(row, kind="image", page=1))
        self.assertEqual(figure_previews(group)[0]["asset_id"], "p")
        row["context_only"] = False
        with self.assertRaises(ValueError):
            extracted_text(group, source)

    def test_theme_directory_entry_is_not_parsed_as_font_xml(self):
        from io import BytesIO
        from zipfile import ZipFile
        from services.draft_first.layout_profile import _fonts

        stream = BytesIO()
        with ZipFile(stream, "w") as z:
            z.writestr("word/theme/", "")
            z.writestr("word/theme/theme1.xml", "<theme/>")
        self.assertEqual(_fonts(stream.getvalue())["referenced"], [])
