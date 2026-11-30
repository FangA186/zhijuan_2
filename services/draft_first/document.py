"""Restricted, immutable edit proposals and revision restoration."""
from copy import deepcopy

from .document_diff import diff_documents
from .validation import DraftValidationError, node_map, public_document, validate_document


class RevisionConflict(DraftValidationError):
    """The proposal was based on a revision other than the current one."""


def _children(document):
    result = {node["node_id"]: [] for node in document["nodes"]}
    for node in document["nodes"]:
        if node["parent_id"] is not None:
            result[node["parent_id"]].append(node["node_id"])
    return result


def _subtree(document, node_id):
    children = _children(document)
    result = []

    def visit(current):
        result.append(current)
        for child in children[current]:
            visit(child)

    visit(node_id)
    return result


def affected_nodes(document, changed_ids):
    """Include descendants and questions sharing any affected material."""
    nodes = node_map(document)
    affected = set()
    materials = set()
    for node_id in changed_ids:
        if node_id not in nodes:
            continue
        affected.update(_subtree(document, node_id))
        current = nodes[node_id]
        while current:
            if current["kind"] == "shared_material":
                materials.add(current["node_id"])
            if current["kind"] in {"question", "subquestion"}:
                affected.add(current["node_id"])
            current = nodes.get(current["parent_id"])
    for material_id in materials:
        parent_id = nodes[material_id]["parent_id"]
        scope = _subtree(document, parent_id) if parent_id else [material_id]
        affected.update(scope)
    order = {node["node_id"]: index for index, node in enumerate(document["nodes"])}
    return sorted(affected, key=order.__getitem__)


def _check_envelope(document, proposal):
    if not isinstance(proposal, dict) or proposal.get("intent") not in {"ASK", "MODIFY"}:
        raise DraftValidationError("proposal intent must be ASK or MODIFY")
    base_revision = proposal.get("base_content_revision")
    if isinstance(base_revision, bool) or base_revision != document["revision"]:
        raise RevisionConflict("proposal base_content_revision does not match current revision")
    targets = proposal.get("target_node_ids")
    operations = proposal.get("operations")
    if (not isinstance(targets, list) or not all(isinstance(t, str) for t in targets)
            or len(set(targets)) != len(targets)):
        raise DraftValidationError("target_node_ids must be a unique string list")
    if not isinstance(operations, list):
        raise DraftValidationError("operations must be a list")
    unknown = set(targets) - set(node_map(document))
    if unknown:
        raise DraftValidationError(f"unknown target nodes: {sorted(unknown)}")
    return set(targets), operations


def _require_scope(node_id, targets):
    if node_id not in targets:
        raise DraftValidationError(f"operation outside target scope: {node_id}")


def _apply(document, operation, targets):
    from .extra_edit_ops import apply_extra
    if apply_extra(document, operation, targets):
        return
    if not isinstance(operation, dict) or operation.get("op") not in {
        "replace_text", "insert_node", "delete_node", "replace_asset"
    }:
        raise DraftValidationError("unsupported edit operation")
    nodes = node_map(document)
    kind = operation["op"]
    fields = {'replace_text': {'op','node_id','text','old_text'},
              'insert_node': {'op','node'}, 'delete_node': {'op','node_id'},
              'replace_asset': {'op','node_id','asset'}}
    if set(operation) - fields[kind]:
        raise DraftValidationError('edit operation contains unsupported fields')
    if kind == "insert_node":
        node = deepcopy(operation.get("node"))
        if not isinstance(node, dict):
            raise DraftValidationError("insert_node requires a node")
        _require_scope(node.get("parent_id"), targets)
        if node.get("node_id") in nodes:
            raise DraftValidationError("inserted node_id already exists")
        siblings = [n for n in document["nodes"] if n["parent_id"] == node["parent_id"]]
        if node.get("order") in {sibling["order"] for sibling in siblings}:
            raise DraftValidationError("inserted node order must be unique among siblings")
        document["nodes"].append(node)
        # Only freshly inserted children of an already-authorized parent become
        # editable in this proposal; existing unselected nodes remain out of scope.
        targets.add(node["node_id"])
        return
    node_id = operation.get("node_id")
    _require_scope(node_id, targets)
    if node_id not in nodes:
        raise DraftValidationError(f"unknown operation node: {node_id}")
    if kind == "replace_text":
        if not isinstance(operation.get("text"), str):
            raise DraftValidationError("replace_text requires text")
        if 'old_text' in operation:
            old = operation['old_text']
            if not isinstance(old, str) or not old or nodes[node_id]['text'].count(old) != 1:
                raise DraftValidationError('old_text must match exactly one nonempty fragment; reload or specify more context')
            nodes[node_id]['text'] = nodes[node_id]['text'].replace(old, operation['text'], 1)
        else:
            nodes[node_id]["text"] = operation["text"]
    elif kind == "replace_asset":
        if nodes[node_id]["kind"] != "image" or not isinstance(operation.get("asset"), dict):
            raise DraftValidationError("replace_asset requires an image and asset")
        nodes[node_id]["asset"] = deepcopy(operation["asset"])
    else:
        if nodes[node_id]["parent_id"] is None and sum(n["parent_id"] is None for n in nodes.values()) <= 1:
            raise DraftValidationError("the last section cannot be deleted; its contents can be cleared")
        removed = set(_subtree(document, node_id))
        document["nodes"] = [n for n in document["nodes"] if n["node_id"] not in removed]


def apply_proposal(document, proposal):
    """Apply ASK read-only or MODIFY atomically, returning diff and impact."""
    validate_document(document)
    targets, operations = _check_envelope(document, proposal)
    if proposal["intent"] == "ASK":
        if operations:
            raise DraftValidationError("ASK proposals cannot contain write operations")
        impact = {"affected_node_ids": [], "stale_artifacts": []}
        return {"document": public_document(document), "diff": [], "impact": impact,
                **impact}
    if not targets or not operations:
        raise DraftValidationError("MODIFY requires targets and operations")
    updated = deepcopy(document)
    for operation in operations:
        _apply(updated, operation, targets)
    updated["revision"] = document["revision"] + 1
    validate_document(updated)
    diff = diff_documents(document, updated)
    if not diff:
        raise DraftValidationError("MODIFY must change at least one public field")
    changed = {entry["node_id"] for entry in diff}
    impact = {"affected_node_ids": affected_nodes(document, changed),
              "stale_artifacts": ["answers", "checks", "derived_files"]}
    return {"document": updated, "diff": diff, "impact": impact, **impact}


def restore_revision(history, revision):
    """Copy a historical state into a new, latest immutable revision."""
    if not history:
        raise DraftValidationError("history cannot be empty")
    for document in history:
        validate_document(document)
    revisions = [document["revision"] for document in history]
    if len(set(revisions)) != len(revisions):
        raise DraftValidationError("history revisions must be unique")
    matches = [document for document in history if document["revision"] == revision]
    if not matches:
        raise DraftValidationError("requested historical revision does not exist")
    restored = deepcopy(matches[0])
    restored["revision"] = max(revisions) + 1
    return restored
