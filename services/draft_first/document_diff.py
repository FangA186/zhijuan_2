"""Public content and formatting changes shown before applying an edit."""
from copy import deepcopy
from .validation import node_map


def diff_documents(before, after):
    """Return public node-level diffs in stable document order."""
    old, new = node_map(before), node_map(after)
    result = []
    ordered = [n["node_id"] for n in before["nodes"]]
    ordered += [n["node_id"] for n in after["nodes"] if n["node_id"] not in old]
    for node_id in ordered:
        previous, current = old.get(node_id), new.get(node_id)
        if previous == current:
            continue
        if previous is None:
            result.append({"op": "insert_node", "node_id": node_id,
                           "before": None, "after": deepcopy(current)})
            continue
        if current is None:
            result.append({"op": "delete_node", "node_id": node_id,
                           "before": deepcopy(previous), "after": None})
            continue
        for field, operation in (("text", "replace_text"), ("asset", "replace_asset"), ("format", "set_format"), ("parent_id", "move_node"), ("order", "move_node")):
            if previous.get(field) != current.get(field):
                result.append({"op": operation, "node_id": node_id,
                               "before": deepcopy(previous.get(field)),
                               "after": deepcopy(current.get(field))})
    for field, op in [('title', 'set_title'), ('format', 'set_document_format')]:
        if before.get(field) != after.get(field):
            result.append({'op':op, 'node_id':'$document', 'before':deepcopy(before.get(field)),
                           'after':deepcopy(after.get(field))})
    return result


