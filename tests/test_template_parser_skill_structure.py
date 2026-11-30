"""Prompt structure constraints stay aligned with the strict node schema."""
from pathlib import Path
import unittest

from tools.template_parse_mapping_schema import template_parse_mapping_schema


class TemplateParserSkillStructureTests(unittest.TestCase):
    def test_skill_declares_flat_section_parent_contract_and_question_kinds(self):
        skill = Path("skills/template-parser/SKILL.md").read_text(encoding="utf-8")
        schema = template_parse_mapping_schema()
        kinds = schema["properties"]["nodes"]["items"]["properties"]["question_kind"]["enum"]
        self.assertIn("section always has `parent_id: null`", skill)
        self.assertIn("Never create a section under another section", skill)
        self.assertIn("Never emit invented values such as `mixed`", skill)
        self.assertIn("short, exact metadata extracted from the source", skill)
        self.assertIn("short metadata needed to identify structure", skill)
        self.assertIn("Section titles must be short and faithful to the source", skill)
        self.assertIn("Score values use integer hundredths: `100` means one point", skill)
        self.assertIn("Preserve explicit child numbers and boundaries as child question nodes", skill)
        self.assertIn("never duplicate an alias", skill)
        for kind in kinds:
            if kind is not None:
                self.assertIn(f"`{kind}`", skill)


if __name__ == "__main__":
    unittest.main()
