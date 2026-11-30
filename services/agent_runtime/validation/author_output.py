"""Narrow normalization for author outputs against their frozen skeleton."""
from __future__ import annotations

import copy


def _output_skeleton(input_payload: object) -> dict | None:
    current = input_payload
    for _ in range(3):
        if not isinstance(current, dict):
            return None
        skeleton = current.get("output_skeleton")
        if isinstance(skeleton, dict):
            return skeleton
        current = current.get("input")
    return None


def _group_bindings(skeleton: dict) -> dict[str, bool]:
    bindings, ambiguous = {}, set()

    def visit(node):
        if not isinstance(node, dict):
            return
        local_id = node.get("local_id")
        if isinstance(local_id, str):
            if local_id in bindings:
                ambiguous.add(local_id)
            else:
                bindings[local_id] = "material_group_id" in node
        children = node.get("children")
        if isinstance(children, list):
            for child in children:
                visit(child)

    visit(skeleton.get("public"))
    return {key: value for key, value in bindings.items() if key not in ambiguous}


def normalize_author_output(candidate: dict, input_payload: object) -> dict:
    """Drop only blank generated group IDs absent from the matching frozen node."""
    result = copy.deepcopy(candidate)
    skeleton = _output_skeleton(input_payload)
    public = result.get("public") if isinstance(result, dict) else None
    if not skeleton or not isinstance(public, dict):
        return result
    bindings = _group_bindings(skeleton)

    def visit(node):
        if not isinstance(node, dict):
            return
        local_id = node.get("local_id")
        if (isinstance(local_id, str) and bindings.get(local_id) is False
                and node.get("material_group_id") == ""):
            node.pop("material_group_id")
        children = node.get("children")
        if isinstance(children, list):
            for child in children:
                visit(child)

    visit(public)
    return result