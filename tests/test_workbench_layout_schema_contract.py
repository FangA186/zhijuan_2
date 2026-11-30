import re
import unittest
from pathlib import Path

from services.workbench.snapshot import _reference_layout_projection
from services.workbench.upload_repository import WORKBENCH_FILE_KINDS, _persistable_file_kind


class WorkbenchLayoutSchemaTests(unittest.TestCase):
    def test_file_kind_registry_matches_authoritative_table_constraint(self):
        schema = (Path(__file__).resolve().parents[1] / "database/009_workbench_sessions.sql").read_text()
        constraint = re.search(r"kind text NOT NULL CHECK \(kind IN \(([^)]*)\)\)", schema)
        self.assertIsNotNone(constraint)
        allowed = frozenset(re.findall(r"'([^']+)'", constraint.group(1)))
        self.assertEqual(WORKBENCH_FILE_KINDS, allowed)
        self.assertEqual(_persistable_file_kind("layout_preview"), None)
        self.assertEqual(_persistable_file_kind("generated"), "generated")

    def test_database_diagnostic_is_not_projected_to_teacher_ui(self):
        raw = "new row violates check constraint workbench_files_kind_check SQLSTATE 23514"
        projected = _reference_layout_projection({"template_id": "t", "status": "FAILED", "error": raw})
        self.assertNotIn("SQLSTATE", projected["error"])
        self.assertNotIn("workbench_files", projected["error"])
        self.assertIn("原件与历史文件已保留", projected["error"])


if __name__ == "__main__":
    unittest.main()
