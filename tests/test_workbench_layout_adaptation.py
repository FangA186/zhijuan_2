import copy
import unittest

from services.workbench.layout_adaptation import apply_overflow_revisions
from services.workbench.reference_layout_renderer import render_reference_template
from services.workbench.layout_workflow import binding_hash


class LayoutAdaptationTests(unittest.TestCase):
    def test_fake_adapter_changes_only_overflow_slot_and_renderer_confirms_fit(self):
        old = {"public": {"local_id": "q1", "kind": "short_answer", "score_x100": 100,
            "prompt": [{"type": "text", "text": "a very long question that overflows its region"}], "options": []},
            "private": {"answers": []}}
        other = {"public": {"local_id": "q2", "kind": "short_answer", "score_x100": 100,
            "prompt": [{"type": "text", "text": "unchanged neighbor question"}], "options": []},
            "private": {"answers": []}}
        rows = [{"slot_id": "g1", "candidate": old, "edit_revision": "a" * 64},
                {"slot_id": "g2", "candidate": other, "edit_revision": "b" * 64}]
        generation = {"plan_snapshot": {"slots": [
            {"slot_id": "g1", "template_slot_id": "t1"}, {"slot_id": "g2", "template_slot_id": "t2"}]}}
        items = [{"question_ref": "source:q1", "template_slot_id": "t1", "generation_slot_id": "g1",
            "expected_edit_revision": "a" * 64, "content_capacity": {"max_line_count_estimate": 1}}]
        calls, saved = [], {}
        def fake_adapter(local_id, slot, request):
            calls.append((local_id, slot["slot_id"], request["content_capacity"] if "content_capacity" in request else request["overflow_regions"][0]["content_capacity"]))
            candidate = copy.deepcopy(old)
            candidate["public"]["prompt"] = [{"type": "text", "text": "short question"}]
            return {"candidate": candidate}
        changed = apply_overflow_revisions(items, generation, rows, generate=fake_adapter,
            update=lambda candidate, local_id, token: saved.update({local_id: candidate}) or candidate)
        self.assertEqual(calls[0][:2], ("q1", "g1"))
        self.assertEqual(changed, ["source:q1"])
        self.assertEqual(saved["q1"]["public"]["prompt"][0]["text"], "short question")
        self.assertEqual(rows[1]["candidate"], other)

        record = {"status": "LOCKED", "version": 1, "locked_version": 1,
            "source_sha256": "c" * 64, "locked_source_sha256": "c" * 64,
            "layout_hash": "d" * 64, "locked_layout_hash": "d" * 64,
            "question_bindings": [], "header_bindings": [], "material_group_bindings": [],
            "locked_bindings_hash": binding_hash([], [], []),
            "layout": {"pages": [{"page": 1, "page_size_pt": {"width": 400, "height": 300},
                "elements": [
                    {"id": "r1", "role": "question", "type": "text", "question_ref": "source:q1",
                     "bbox": {"x": 10, "y": 10, "width": 220, "height": 30}, "confidence": 1},
                    {"id": "r2", "role": "question", "type": "text", "question_ref": "source:q2",
                     "bbox": {"x": 10, "y": 60, "width": 220, "height": 30}, "confidence": 1}]}]}}
        content = {"questions": [
            {"id": "source:q1", "text": saved["q1"]["public"]["prompt"][0]["text"]},
            {"id": "source:q2", "text": rows[1]["candidate"]["public"]["prompt"][0]["text"]}],
            "fields": {}, "materials": {}}
        _, _, report = render_reference_template(record, content)
        self.assertEqual(report["status"], "FIT")
        self.assertTrue(report["accepted"])

    def test_material_parent_revision_preserves_other_children(self):
        old = {"public": {"local_id": "group", "kind": "material_group", "prompt": [{"type": "text", "text": "passage"}],
            "children": [{"local_id": "q1", "template_slot_id": "t1", "prompt": [{"type": "text", "text": "keep"}]},
                {"local_id": "q2", "template_slot_id": "t2", "prompt": [{"type": "text", "text": "long"}]}]},
            "private": {"answers": [{"local_question_id": "q1", "answer_text": "A"},
                {"local_question_id": "q2", "answer_text": "B"}]}}
        generated = copy.deepcopy(old)
        generated["public"]["children"][0]["prompt"] = [{"type": "text", "text": "changed other"}]
        generated["public"]["children"][1]["prompt"] = [{"type": "text", "text": "short q2"}]
        generated["private"]["answers"][1]["answer_text"] = "B revised"
        generation = {"plan_snapshot": {"slots": [{"slot_id": "group-slot", "kind": "material_group",
            "child_slots": [{"template_slot_id": "t1"}, {"template_slot_id": "t2"}]}]}}
        rows = [{"slot_id": "group-slot", "candidate": old, "edit_revision": "e" * 64}]
        saved = {}
        items = [{"question_ref": "source:q2", "template_slot_id": "t2", "generation_slot_id": "group-slot",
            "expected_edit_revision": "e" * 64, "content_capacity": {"max_line_count_estimate": 1}}]
        apply_overflow_revisions(items, generation, rows, generate=lambda *_: {"candidate": generated},
            update=lambda candidate, *_: saved.update(candidate=candidate) or candidate)
        children = saved["candidate"]["public"]["children"]
        answers = saved["candidate"]["private"]["answers"]
        self.assertEqual(children[0]["prompt"][0]["text"], "keep")
        self.assertEqual(children[1]["prompt"][0]["text"], "short q2")
        self.assertEqual(answers[0]["answer_text"], "A")
        self.assertEqual(answers[1]["answer_text"], "B revised")

    def test_material_overflow_revision_changes_parent_text_only(self):
        old = {"public": {"local_id": "group", "kind": "material_group",
            "prompt": [{"type": "text", "text": "a very long shared passage"}],
            "children": [{"local_id": "q1", "template_slot_id": "t1", "prompt": [{"type": "text", "text": "child stays"}]}]},
            "private": {"answers": [{"local_question_id": "q1", "answer_text": "A"}]}}
        generated = copy.deepcopy(old)
        generated["public"]["prompt"] = [{"type": "text", "text": "short shared passage"}]
        generated["public"]["children"][0]["prompt"] = [{"type": "text", "text": "wrong child rewrite"}]
        generation = {"plan_snapshot": {"slots": [{"slot_id": "group-slot", "kind": "material_group",
            "material_group_id": "mg1", "child_slots": [{"template_slot_id": "t1"}]}]}}
        rows = [{"slot_id": "group-slot", "candidate": old, "edit_revision": "f" * 64}]
        saved = {}
        item = {"question_ref": "material_group:source1", "template_slot_id": None,
            "generation_slot_id": "group-slot", "expected_edit_revision": "f" * 64,
            "content_capacity": {"max_line_count_estimate": 2}, "is_material": True}
        apply_overflow_revisions([item], generation, rows, generate=lambda *_: {"candidate": generated},
            update=lambda candidate, *_: saved.update(candidate=candidate) or candidate)
        self.assertEqual(saved["candidate"]["public"]["prompt"][0]["text"], "short shared passage")
        self.assertEqual(saved["candidate"]["public"]["children"][0]["prompt"][0]["text"], "child stays")
        self.assertEqual(saved["candidate"]["private"]["answers"][0]["answer_text"], "A")


if __name__ == "__main__":
    unittest.main()
