"""Lock identity stays bound to the exact structure and layout admitted."""
import unittest

from services.workbench.layout_workflow import binding_hash, freeze_layout_snapshot, layout_snapshot_matches


class ReferenceLayoutAdmissionTests(unittest.TestCase):
    def test_frozen_layout_identity_rejects_later_layout_or_structure_change(self):
        questions = [{"question_ref": "source-q1", "structure_question_id": "q1", "template_slot_id": "s:q1"}]
        headers, materials = [], []
        digest = binding_hash(questions, headers, materials)
        record = {"status": "LOCKED", "template_id": "t1", "version": 2,
            "locked_version": 2, "layout_hash": "layout-2", "locked_layout_hash": "layout-2",
            "source_sha256": "source-hash", "locked_source_sha256": "source-hash",
            "bindings_hash": digest, "locked_bindings_hash": digest, "structure_version": 3,
            "question_bindings": questions, "header_bindings": headers, "material_group_bindings": materials}
        frozen = freeze_layout_snapshot(record, {"version": 3})
        self.assertTrue(layout_snapshot_matches(frozen, record, "session", "session", 3, 3))
        changed = dict(record, layout_hash="layout-3")
        self.assertFalse(layout_snapshot_matches(frozen, changed, "session", "session", 3, 3))
        self.assertFalse(layout_snapshot_matches(frozen, record, "session", "session", 4, 3))


if __name__ == "__main__": unittest.main()
