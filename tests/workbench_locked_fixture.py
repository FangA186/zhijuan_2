"""Synthetic source geometry validated by the production lockability gate."""
import hashlib
import json
from services.workbench.layout_workflow import assert_lockable, binding_hash


def locked_layout_fixture():
    source = hashlib.sha256(b'test-only immutable source').hexdigest()
    layout = {"pages": [{"page": 1, "page_size_pt": {"width": 595, "height": 842},
        "physical_page_status": "source_document", "elements": [{"role": "question",
            "type": "region", "question_ref": "source-q1", "bbox": [20, 20, 500, 200],
            "confidence": 1}]}]}
    questions = [{"question_ref": "source-q1", "structure_question_id": "q1", "template_slot_id": "s:q1"}]
    assert_lockable(layout, questions, [], [], source_sha256=source, version=1)
    digest = binding_hash(questions, [], [])
    layout_hash = hashlib.sha256(json.dumps(layout, sort_keys=True).encode()).hexdigest()
    return {"status": "LOCKED", "template_id": "test-template", "version": 1,
        "locked_version": 1, "layout_hash": layout_hash, "locked_layout_hash": layout_hash,
        "source_sha256": source, "locked_source_sha256": source, "structure_version": 1,
        "bindings_hash": digest, "locked_bindings_hash": digest,
        "question_bindings": questions, "header_bindings": [], "material_group_bindings": [], "layout": layout}
