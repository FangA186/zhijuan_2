"""Bridge draft-first PaperContent nodes into the native public-question shape.

The native reference renderer (``render_native_public``) consumes a ``questions`` list in
``public-question.schema.json``. This module is the deterministic half of that bridge: it
projects PaperContent onto questions deterministically (section metadata, composite
questions as ``material_group``, options, image assets, answer-space lines and score_x100).
Ambiguity that only the semantic binding step can resolve (exact question kind, which
table is a scoring frame, which image is a prompt figure) is deliberately left to that
step and surfaced as ``unknowns`` rather than guessed silently.
"""
from __future__ import annotations
from .native_projection import answer_lines, project_context


def _children(content):
    grouped = {}
    for node in content["nodes"]:
        grouped.setdefault(node["parent_id"], []).append(node)
    for siblings in grouped.values():
        siblings.sort(key=lambda n: (n["order"], n["node_id"]))
    return grouped


def _leaf_kind(children):
    return "single_choice" if any(c["kind"] == "option" for c in children) else "short_answer"


def _prompt_blocks(node, children):
    blocks = []
    if node.get("number_label"):
        text = (node.get("text") or "")
        prefix = f"第{node['number_label']}题 " if node["kind"] == "question" else f"{node['number_label']} "
        text = prefix + text
    else:
        text = node.get("text") or ""
    if text.strip():
        blocks.append({"type": "text", "text": text})
    for child in children:
        if child["kind"] == "image" and child.get("asset"):
            blocks.append({"type": "asset", "asset_id": child["asset"]["asset_id"],
                           "alt": child["asset"].get("alt_text") or ""})
    return blocks or [{"type": "text", "text": ""}]


def _score(scores, node_id):
    value = scores.get(node_id)
    return value if isinstance(value, int) and value > 0 else None


def _to_question(node, children, scores, section, unknowns):
    kind = _leaf_kind(children.get(node["node_id"], []))
    options = [{"id": child["node_id"], "content": [{"type": "text", "text": child["text"] or ""}]}
               for child in children.get(node["node_id"], []) if child["kind"] == "option"]
    if kind == "single_choice" and len(options) < 2:
        unknowns.append(f"{node['node_id']}: 选项不足，无法确定单选结构")
    spaces = [c for c in children.get(node["node_id"], []) if c["kind"] == "answer_space"]
    question = {"local_id": node["node_id"], "kind": kind,
                "prompt": _prompt_blocks(node, children.get(node["node_id"], [])),
                "options": options, "score_x100": _score(scores, node["node_id"]),
                "material_ids": [], "children": [], "answer_space_lines": sum(answer_lines(n) for n in spaces),
                **section}
    return question


def draft_content_to_native(content, scoring=None, *, projection=None):
    """Return questions and diagnostics; null scores require the draft-only contract.

    Pass a projection dict to receive all non-question public content. Both channels
    must be bound before rendering; this function does not infer material dependencies.
    """
    children = _children(content)
    scores = {}
    for item in (scoring or {}).get("items", []):
        if item.get("kind") == "question" and item.get("status") == "KNOWN":
            for owner in item.get("owner_node_ids", []):
                scores[owner] = item.get("points_x100") or 0
    roots = sorted((n for n in content["nodes"] if n["parent_id"] is None),
                   key=lambda n: (n["order"], n["node_id"]))
    questions, unknowns = [], []
    section_order = 0
    for root in roots:
        if root["kind"] != "section":
            continue
        section_order += 1
        section = {"section_id": root["node_id"], "section_title": root.get("text") or "",
                   "section_order": section_order}
        for node in children.get(root["node_id"], []):
            if node["kind"] != "question":
                continue
            sub = [c for c in children.get(node["node_id"], []) if c["kind"] == "subquestion"]
            if sub:
                group = {"local_id": node["node_id"], "kind": "material_group",
                         "prompt": _prompt_blocks(node, children.get(node["node_id"], [])),
                         "options": [], "score_x100": 0 if scoring else None, "material_ids": [],
                         "children": [_to_question(c, children, scores, section, unknowns) for c in sub],
                         "answer_space_lines": 0, **section}
                questions.append(group)
            else:
                questions.append(_to_question(node, children, scores, section, unknowns))
    consumed = {n["node_id"] for n in content["nodes"] if n["kind"] == "section"}
    consumed.update(n["node_id"] for n in content["nodes"] if n["kind"] == "answer_space" and not n.get("text"))
    def covered(question):
        consumed.add(question['local_id'])
        for node in children.get(question['local_id'], []):
            if node['kind'] in {'option', 'image'}:
                consumed.add(node['node_id'])
        for child in question['children']:
            covered(child)
    for question in questions:
        covered(question)
    extra = project_context(content, consumed)
    unknowns.extend(extra.pop('unknowns'))
    if projection is not None:
        projection.update(extra)
    elif extra['public_context'] or extra['public_assets']:
        unknowns.append('公开上下文未接收：调用方必须传入 projection 并完整绑定材料及作答区')
    return questions, unknowns