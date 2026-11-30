import unittest
from copy import deepcopy

from services.draft_first import (
    DraftValidationError, apply_scoring_plan, calculate_scores,
    validate_scoring_plan,
)
from tests.draft_fixture import paper_document, score_item, scoring_plan


class ScoringValidationTests(unittest.TestCase):
    def setUp(self):
        self.plan = scoring_plan()

    def item(self, item_id):
        return next(item for item in self.plan["items"] if item["item_id"] == item_id)

    def test_valid_plan_binds_to_exact_content_and_public_owners(self):
        document = paper_document()
        self.assertIs(validate_scoring_plan(self.plan, document), self.plan)
        wrong_revision = deepcopy(self.plan)
        wrong_revision["content_revision"] = 2
        with self.assertRaises(DraftValidationError):
            validate_scoring_plan(wrong_revision, document)
        unknown_owner = deepcopy(self.plan)
        unknown_owner["items"][1]["owner_node_ids"] = ["missing"]
        with self.assertRaises(DraftValidationError):
            validate_scoring_plan(unknown_owner, document)

    def test_duplicate_item_and_owner_are_rejected(self):
        duplicate_item = deepcopy(self.plan)
        duplicate_item["items"][1]["item_id"] = "sub"
        with self.assertRaises(DraftValidationError):
            validate_scoring_plan(duplicate_item)
        duplicate_owner = deepcopy(self.plan)
        duplicate_owner["items"][2]["owner_node_ids"] = ["q1"]
        with self.assertRaises(DraftValidationError):
            validate_scoring_plan(duplicate_owner)
        within_item = deepcopy(self.plan)
        within_item["items"][1]["owner_node_ids"] = ["q1", "q1"]
        with self.assertRaises(DraftValidationError):
            validate_scoring_plan(within_item)

    def test_cycles_bad_parents_and_bonus_nesting_are_rejected(self):
        cyclic = deepcopy(self.plan)
        cyclic["items"].append(score_item("sub2", "subtotal", ["new"], 0))
        self.assertIsNotNone(cyclic)
        cyclic["items"][0]["included_in_item_id"] = "sub2"
        cyclic["items"][-1]["included_in_item_id"] = "sub"
        with self.assertRaises(DraftValidationError):
            validate_scoring_plan(cyclic)
        bad_parent = deepcopy(self.plan)
        bad_parent["items"][1]["included_in_item_id"] = "i2"
        with self.assertRaises(DraftValidationError):
            validate_scoring_plan(bad_parent)
        nested_bonus = deepcopy(self.plan)
        nested_bonus["items"][-1]["included_in_item_id"] = "sub"
        with self.assertRaises(DraftValidationError):
            validate_scoring_plan(nested_bonus)

    def test_independent_requires_visible_owner_and_schema_is_strict(self):
        independent = deepcopy(self.plan)
        independent["items"][4]["owner_node_ids"] = []
        with self.assertRaises(DraftValidationError):
            validate_scoring_plan(independent)
        for mutation in ("kind", "points", "extra"):
            candidate = deepcopy(self.plan)
            if mutation == "kind":
                candidate["items"][0]["kind"] = "mystery"
            elif mutation == "points":
                candidate["items"][1]["points_x100"] = -1
            else:
                candidate["items"][1]["rubric"] = "private"
            with self.subTest(mutation=mutation):
                with self.assertRaises(DraftValidationError):
                    validate_scoring_plan(candidate)
        not_applicable = deepcopy(self.plan)
        not_applicable["status"] = "NOT_APPLICABLE"
        with self.assertRaises(DraftValidationError):
            validate_scoring_plan(not_applicable)


class ScoreCalculationTests(unittest.TestCase):
    def setUp(self):
        self.plan = scoring_plan()

    def item(self, item_id):
        return next(item for item in self.plan["items"] if item["item_id"] == item_id)

    def test_independent_subtotal_and_bonus_calculate_without_double_count(self):
        result = calculate_scores(self.plan)
        self.assertEqual(result["regular_x100"], 10000)
        self.assertEqual(result["maximum_x100"], 10000)
        self.assertEqual(result["bonus_x100"], 500)
        self.assertEqual(result["target_difference_x100"], 0)
        self.assertEqual(result["unknown_item_ids"], [])
        self.assertEqual(result["subtotals"]["sub"]["calculated_x100"], 9800)
        self.assertTrue(result["subtotals"]["sub"]["matches"])
        self.item("sub")["points_x100"] = 1
        recalculated = calculate_scores(self.plan)
        self.assertEqual(recalculated["regular_x100"], 10000)
        self.assertFalse(recalculated["subtotals"]["sub"]["matches"])

    def test_unknown_is_not_zero_and_unresolved_overrides_number(self):
        self.item("i3")["points_x100"] = None
        self.item("i3")["status"] = "UNRESOLVED"
        result = calculate_scores(self.plan)
        self.assertIsNone(result["regular_x100"])
        self.assertIsNone(result["maximum_x100"])
        self.assertIsNone(result["target_difference_x100"])
        self.assertIsNone(result["subtotals"]["sub"]["calculated_x100"])
        self.assertEqual(result["unknown_item_ids"], ["i3"])
        self.item("i3")["points_x100"] = 4200
        self.assertIsNone(calculate_scores(self.plan)["regular_x100"])

    def test_bonus_is_separate_and_unknown_optional_bonus_does_not_zero_base(self):
        self.item("extra")["contributes_to_maximum"] = True
        result = calculate_scores(self.plan)
        self.assertEqual((result["regular_x100"], result["bonus_x100"]), (10000, 500))
        self.assertEqual(result["maximum_x100"], 10500)
        self.item("extra")["contributes_to_maximum"] = False
        self.item("extra")["points_x100"] = None
        self.item("extra")["status"] = "UNRESOLVED"
        result = calculate_scores(self.plan)
        self.assertIsNone(result["bonus_x100"])
        self.assertEqual(result["maximum_x100"], 10000)

    def test_explicit_zero_and_non_contributing_item_are_distinct(self):
        self.item("writing")["points_x100"] = 0
        result = calculate_scores(self.plan)
        self.assertEqual(result["regular_x100"], 9800)
        self.assertNotIn("writing", result["unknown_item_ids"])
        self.item("writing")["contributes_to_maximum"] = False
        self.assertEqual(calculate_scores(self.plan)["regular_x100"], 9800)

    def test_apply_allocates_next_revision_without_mutating_candidate(self):
        document = paper_document()
        candidate = deepcopy(self.plan)
        candidate["revision"] = 99
        original = deepcopy(candidate)
        applied = apply_scoring_plan(document, candidate, self.plan)
        self.assertEqual(applied["revision"], 2)
        self.assertEqual(applied["content_revision"], document["revision"])
        self.assertEqual(candidate, original)
        candidate["content_revision"] = 2
        with self.assertRaises(DraftValidationError):
            apply_scoring_plan(document, candidate)


    def test_single_child_subtotal_is_closed_deterministically(self):
        document = paper_document()
        plan = deepcopy(self.plan)
        plan["content_revision"] = document["revision"]
        plan["items"] = [
            score_item("sub26", "subtotal", ["s"], 2600),
            score_item("only", "question", ["q1"], None, "sub26"),
        ]
        result = apply_scoring_plan(document, plan, None)
        totals = calculate_scores(result)
        self.assertEqual(totals["maximum_x100"], 2600)
        self.assertEqual(totals["unknown_item_ids"], [])


if __name__ == "__main__":
    unittest.main()
