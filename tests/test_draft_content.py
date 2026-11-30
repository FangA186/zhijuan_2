import unittest
from copy import deepcopy

from services.draft_first import (
    DraftValidationError, RevisionConflict, apply_proposal, node_hashes,
    restore_revision, validate_document, validate_paper,
)
from tests.draft_fixture import asset, changed, node, paper_document, proposal


class ContentValidationTests(unittest.TestCase):
    def setUp(self):
        self.document = paper_document()

    def test_schema_and_normalized_public_copy(self):
        original = deepcopy(self.document)
        projected = validate_paper(self.document)
        self.assertEqual(projected, original)
        self.assertIsNot(projected, self.document)
        projected["nodes"][0]["text"] = "副本"
        self.assertEqual(self.document, original)
        invalid = deepcopy(self.document)
        invalid["nodes"][1]["answer"] = "secret"
        with self.assertRaises(DraftValidationError):
            validate_document(invalid)
        with self.assertRaises(DraftValidationError):
            validate_document({**self.document, "mode": "legacy_scored_v1"})

    def test_private_answer_markers_are_rejected(self):
        for text in ("参考答案：42", "解析：略", "评分标准：每步2分", "rubric: secret"):
            with self.subTest(text=text):
                with self.assertRaises(DraftValidationError):
                    validate_document(changed(self.document, "p1", text=text))
        leaked_alt = changed(self.document, "img", asset={**asset(), "alt_text": "答案：42"})
        with self.assertRaises(DraftValidationError):
            validate_document(leaked_alt)

    def test_unique_ids_parents_root_and_reachability(self):
        cases = []
        duplicate = deepcopy(self.document)
        duplicate["nodes"][1]["node_id"] = "s"
        cases.append(duplicate)
        cases.append(changed(self.document, "q1", parent_id="missing"))
        cases.append(changed(self.document, "p1", parent_id="s"))
        multiple_roots = deepcopy(self.document)
        multiple_roots["nodes"].append(node("other", "section", None, 1))
        validate_document(multiple_roots)  # Multiple top-level sections are valid.
        bad_root = deepcopy(self.document)
        bad_root["nodes"].append(node("other", "question", None, 1))
        cases.append(bad_root)
        cycle = deepcopy(self.document)
        cycle["nodes"] += [node("s2", "section", "s3", 0),
                           node("s3", "section", "s2", 0)]
        cases.append(cycle)
        for value in cases:
            with self.subTest(value=value["nodes"][-1]["node_id"]):
                with self.assertRaises(DraftValidationError):
                    validate_document(value)

    def test_sibling_order_and_asset_placement(self):
        with self.assertRaises(DraftValidationError):
            validate_document(changed(self.document, "q2", order=2))
        validate_document(changed(self.document, "q2", order=8))  # Gaps preserve hashes.
        with self.assertRaises(DraftValidationError):
            validate_document(changed(self.document, "p1", asset=asset()))
        stable = node_hashes(self.document)
        self.assertEqual(stable, node_hashes(deepcopy(self.document)))
        self.assertNotEqual(stable["q1"], node_hashes(changed(self.document, "q1", text="改"))["q1"])


class ProposalTests(unittest.TestCase):
    def setUp(self):
        self.document = paper_document()

    def test_ask_is_read_only_and_cannot_hide_writes(self):
        original = deepcopy(self.document)
        result = apply_proposal(self.document, proposal(intent="ASK"))
        self.assertEqual(result["document"], original)
        self.assertEqual((result["diff"], result["impact"]["affected_node_ids"]), ([], []))
        self.assertEqual(self.document, original)
        write = {"op": "replace_text", "node_id": "q1", "text": "改"}
        with self.assertRaises(DraftValidationError):
            apply_proposal(self.document, proposal(intent="ASK", operations=[write]))

    def test_modify_replace_has_cas_diff_and_untouched_hashes(self):
        before = node_hashes(self.document)
        operation = {"op": "replace_text", "node_id": "q1", "text": "修改后"}
        result = apply_proposal(self.document, proposal(operations=[operation]))
        updated = result["document"]
        self.assertEqual(updated["revision"], 2)
        self.assertEqual(self.document["revision"], 1)
        self.assertEqual(result["diff"][0]["before"], "第一题")
        after = node_hashes(updated)
        self.assertNotEqual(before["q1"], after["q1"])
        for node_id in before.keys() - {"q1"}:
            self.assertEqual(before[node_id], after[node_id])
        with self.assertRaises(RevisionConflict):
            apply_proposal(updated, proposal(operations=[operation]))

    def test_scope_and_unknown_nodes_are_hard_errors(self):
        operation = {"op": "replace_text", "node_id": "p1", "text": "越界"}
        with self.assertRaises(DraftValidationError):
            apply_proposal(self.document, proposal(operations=[operation]))
        with self.assertRaises(DraftValidationError):
            apply_proposal(self.document, proposal(targets=["unknown"], operations=[]))
        with self.assertRaises(DraftValidationError):
            apply_proposal(self.document, proposal(targets=["q1", "q1"]))

    def test_insert_delete_and_restore_create_new_revisions(self):
        inserted_node = node("pnew", "paragraph", "q2", 1, "新增段落")
        insert = {"op": "insert_node", "node": inserted_node}
        result = apply_proposal(self.document, proposal(targets=["q2"], operations=[insert]))
        self.assertEqual(result["document"]["revision"], 2)
        self.assertIn("pnew", node_hashes(result["document"]))
        duplicate_insert = proposal(targets=["q2"], operations=[insert])
        duplicate_insert["base_content_revision"] = 2
        with self.assertRaises(DraftValidationError):
            apply_proposal(result["document"], duplicate_insert)
        delete = {"op": "delete_node", "node_id": "q1"}
        deleted = apply_proposal(self.document, proposal(operations=[delete]))["document"]
        remaining_hashes = node_hashes(deleted)
        self.assertTrue({"q1", "p1", "img", "space1"}.isdisjoint(remaining_hashes))
        for node_id, digest in remaining_hashes.items():
            self.assertEqual(digest, node_hashes(self.document)[node_id])
        restored = restore_revision([self.document, deleted], 1)
        self.assertEqual(restored["revision"], 3)
        self.assertEqual(restored["nodes"], self.document["nodes"])
        with self.assertRaises(DraftValidationError):
            apply_proposal(self.document, proposal(targets=["s"], operations=[
                {"op": "delete_node", "node_id": "s"}]))

    def test_shared_material_and_asset_impacts(self):
        material = {"op": "replace_text", "node_id": "mat", "text": "材料已改"}
        result = apply_proposal(self.document, proposal(targets=["mat"], operations=[material]))
        self.assertTrue({"q1", "q2", "q3"}.issubset(result["impact"]["affected_node_ids"]))
        self.assertIn("answers", result["impact"]["stale_artifacts"])
        replacement = {"op": "replace_asset", "node_id": "img", "asset": asset("b")}
        result = apply_proposal(self.document, proposal(targets=["img"], operations=[replacement]))
        self.assertIn("q1", result["impact"]["affected_node_ids"])
        self.assertEqual(result["diff"][0]["after"]["sha256"], "b" * 64)
        with self.assertRaises(DraftValidationError):
            apply_proposal(self.document, proposal(operations=[replacement]))


if __name__ == "__main__":
    unittest.main()
