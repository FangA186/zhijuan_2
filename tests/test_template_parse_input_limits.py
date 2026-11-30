"""The global map accepts bounded complete documents without truncation."""
import unittest
from unittest.mock import patch

from services.template_documents.parse_mapping import (
    MAX_TEMPLATE_PARSE_INPUT_BYTES, compact_source_input,
)
from services.template_documents.runtime import TemplateParserRuntime
from services.template_documents.validation import DocumentUnconfirmable
from services.template_documents.parse_mapping_validation import check_mapping


class TemplateParseInputLimitTests(unittest.TestCase):
    def test_long_unicode_document_over_old_character_limit_is_accepted(self):
        source = [{"source_id": "s1", "text": "题" * 20_000, "kind": "text"}]
        compact, aliases = compact_source_input(source, "t1")
        encoded = str(compact[0]["text"]).encode("utf-8")
        self.assertGreater(len(source[0]["text"]), 16_000)
        self.assertLess(len(encoded), MAX_TEMPLATE_PARSE_INPUT_BYTES)
        self.assertEqual(aliases["s001"], "s1")

    def test_json_utf8_bytes_over_limit_fail_closed_without_truncation(self):
        cases = [("题" * 27_000,), ('"' * 41_000,), ("题" * 14_000, "字" * 14_000)]
        for texts in cases:
            sources = [{"source_id": f"s{i}", "text": text} for i, text in enumerate(texts)]
            with self.subTest(chars=sum(map(len, texts))), self.assertRaises(DocumentUnconfirmable) as raised:
                compact_source_input(sources, "t1")
            self.assertIn("原件已保留", str(raised.exception))

    def test_runtime_uses_same_byte_limit_for_complete_mapping_input(self):
        class Probe:
            def run_stage(self, request, *_args):
                self.request = request
                return None

        runtime = TemplateParserRuntime(Probe())
        with patch.object(runtime, "require_isolated_profile"):
            runtime.parse_chunk({"job_id": "j1", "template_id": "t1", "deadline_utc": ""}, 0,
                [{"source_id": "s001", "kind": "text", "text": "题" * 20_000}],
                lambda _: None, lambda: False)
        self.assertEqual(runtime.adapter.request.schema_name, "template_parse_map_v1")

    def test_missing_section_parent_is_a_safe_validation_error(self):
        mapping = {"schema_version": 1, "template_id": "t1", "document_title": "",
            "duration_minutes": None, "total_score_x100": None, "nodes": [{
                "id": "sec1", "kind": "section", "parent_id": "missing", "order": 0,
                "title": "", "label": "", "question_kind": None, "score_x100": None,
                "material_ids": [], "source_ids": [], "math_source_ids": []}],
            "document_source_ids": [], "answer_sources": [], "unclassified_source_ids": []}
        with self.assertRaises(DocumentUnconfirmable):
            check_mapping(mapping, "t1", {})


if __name__ == "__main__":
    unittest.main()
