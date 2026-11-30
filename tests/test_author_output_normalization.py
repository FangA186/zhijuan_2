"""Author-only blank binding normalization, without weakening candidate schemas."""
import copy
import unittest

from services.hermes_adapter.author_output import normalize_author_output


class AuthorOutputNormalizationTests(unittest.TestCase):
    def test_blank_unbound_fields_are_removed_for_raw_and_scoped_inputs(self):
        skeleton = {"public": {"local_id": "q1", "prompt": [{"text": "frozen"}],
            "material_ids": [], "children": []}}
        candidate = {"public": {**copy.deepcopy(skeleton["public"]), "material_group_id": ""},
            "private": {"answers": [{"value": "answer"}]}}
        expected = copy.deepcopy(candidate)
        expected["public"].pop("material_group_id")
        for payload in ({"output_skeleton": skeleton},
                {"input": {"input": {"output_skeleton": skeleton}}}):
            with self.subTest(scoped=payload is not skeleton):
                actual = normalize_author_output(candidate, payload)
                self.assertEqual(actual, expected)
        self.assertEqual(candidate["public"]["material_group_id"], "")

    def test_real_group_binding_and_bad_blank_value_are_never_rewritten(self):
        skeleton = {"public": {"local_id": "g1", "material_group_id": "group-7",
            "children": [{"local_id": "q1", "material_group_id": "group-7", "children": []}]}}
        candidate = {"public": {"local_id": "g1", "material_group_id": "",
            "children": [{"local_id": "q1", "material_group_id": "", "children": []}]},
            "private": {"answers": []}}
        self.assertEqual(normalize_author_output(candidate, {"output_skeleton": skeleton}), candidate)

    def test_only_same_local_id_is_normalized(self):
        skeleton = {"public": {"local_id": "q1", "children": []}}
        candidate = {"public": {"local_id": "other", "material_group_id": "", "children": []}}
        self.assertEqual(normalize_author_output(candidate, {"output_skeleton": skeleton}), candidate)

    def test_shared_parent_and_child_blank_bindings_are_preserved(self):
        skeleton = {"public": {"local_id": "g1", "material_group_id": "group-7",
            "children": [{"local_id": "q1", "material_group_id": "group-7", "children": []}]}}
        candidate = {"public": {"local_id": "g1", "material_group_id": "",
            "children": [{"local_id": "q1", "material_group_id": "", "children": []}]}}
        actual = normalize_author_output(candidate, {"output_skeleton": skeleton})
        self.assertEqual(actual, candidate)

    def test_ambiguous_skeleton_ids_are_not_normalized(self):
        skeleton = {"public": {"local_id": "q1", "children": [
            {"local_id": "q1", "material_group_id": "group-7", "children": []}]}}
        candidate = {"public": {"local_id": "q1", "material_group_id": "", "children": []}}
        actual = normalize_author_output(candidate, {"output_skeleton": skeleton})
        self.assertEqual(actual["public"]["material_group_id"], "")

    def test_invalid_children_shape_is_preserved_for_schema_validation(self):
        skeleton = {"public": {"local_id": "q1", "material_group_id": "group-7", "children": None}}
        candidate = {"public": {"local_id": "q1", "material_group_id": "", "children": None}}
        actual = normalize_author_output(candidate, {"output_skeleton": skeleton})
        self.assertIsNone(actual["public"]["children"])
        self.assertEqual(actual["public"]["material_group_id"], "")


if __name__ == "__main__":
    unittest.main()
