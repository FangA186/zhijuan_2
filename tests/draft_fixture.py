"""Synthetic draft-first fixtures; no model, storage, or external I/O."""
from copy import deepcopy


def asset(fill="a"):
    return {"asset_id": f"asset-{fill}", "sha256": fill * 64,
            "media_type": "image/png", "alt_text": "几何示意图"}


def node(node_id, kind, parent_id, order, text="", with_asset=False):
    return {"node_id": node_id, "kind": kind, "parent_id": parent_id,
            "order": order, "number_label": None, "text": text,
            "asset": asset() if with_asset else None, "source_refs": []}


def paper_document():
    nodes = [
        node("s", "section", None, 0, "综合练习"),
        node("q1", "question", "s", 0, "第一题"),
        node("p1", "paragraph", "q1", 0, "计算 26 分对应的小题"),
        node("img", "image", "q1", 1, "见图", True),
        node("space1", "answer_space", "q1", 2),
        node("q2", "question", "s", 1, "第二题"),
        node("p2", "paragraph", "q2", 0, "计算 30 分对应的小题"),
        node("q3", "question", "s", 2, "第三题"),
        node("p3", "paragraph", "q3", 0, "计算 42 分对应的小题"),
        node("mat", "shared_material", "s", 3, "共享材料"),
        node("pmat", "paragraph", "mat", 0, "三题共用的公开材料"),
        node("writing", "paragraph", "s", 4, "书写评价栏"),
        node("bonus", "paragraph", "s", 5, "附加题"),
    ]
    return {"schema_version": 1, "mode": "draft_first_v1", "revision": 1,
            "title": "合成初稿", "status": "EDITABLE_DRAFT",
            "completeness_issues": [], "nodes": nodes}


def score_item(item_id, kind, owners, points, included=None, contributes=True):
    return {"item_id": item_id, "kind": kind, "owner_node_ids": owners,
            "points_x100": points, "contributes_to_maximum": contributes,
            "included_in_item_id": included, "source_evidence": [], "status": "KNOWN"}


def scoring_plan():
    return {
        "schema_version": 1, "revision": 1, "content_revision": 1,
        "status": "PROPOSED", "target_total_score_x100": 10000,
        "source_declared_total_score_x100": 10000,
        "items": [
            score_item("sub", "subtotal", ["s"], 9800),
            score_item("i1", "question", ["q1"], 2600, "sub"),
            score_item("i2", "question", ["q2"], 3000, "sub"),
            score_item("i3", "question", ["q3"], 4200, "sub"),
            score_item("writing", "independent", ["writing"], 200),
            score_item("extra", "bonus", ["bonus"], 500, contributes=False),
        ],
    }


def proposal(intent="MODIFY", targets=None, operations=None):
    return {"base_content_revision": 1, "intent": intent,
            "target_node_ids": ["q1"] if targets is None else targets,
            "operations": [] if operations is None else operations}


def changed(document, node_id, **values):
    result = deepcopy(document)
    target = next(n for n in result["nodes"] if n["node_id"] == node_id)
    target.update(values)
    return result
