"""Pure validation and public projection for draft-first paper content."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re

from jsonschema import Draft202012Validator

_CONTRACTS = Path(__file__).resolve().parents[2] / "contracts"
_CONTENT_SCHEMA = json.loads(
    (_CONTRACTS / "paper-content-v1.schema.json").read_text(encoding="utf-8")
)
_PRIVATE_TEXT = re.compile(
    r"(?:参考答案|答案|解析|评分标准|评分细则)\s*[:：]|"
    r"(?:rubric|private_context)\s*[:：]",
    re.IGNORECASE,
)
_PARENTS = {
    "section": {"section"},
    "question": {"section", "shared_material"},
    "subquestion": {"question"},
    "shared_material": {"section", "question"},
    "paragraph": {"section", "question", "subquestion", "shared_material"},
    "option": {"question", "subquestion"},
    "image": {"section", "question", "subquestion", "shared_material", "paragraph"},
    "answer_space": {"question", "subquestion"},
}


class DraftValidationError(ValueError):
    """A malformed, unsafe, or inconsistent domain value."""


def schema_validate(value, schema):
    """Validate with the repository's JSON Schema draft and a readable path."""
    errors = sorted(Draft202012Validator(schema).iter_errors(value), key=lambda e: e.path)
    if errors:
        error = errors[0]
        path = "$" + "".join(f"[{part!r}]" for part in error.absolute_path)
        raise DraftValidationError(f"{path}: {error.message}")
    return value


def node_map(document):
    return {node["node_id"]: node for node in document["nodes"]}


def _check_public_text(document):
    values = [document["title"]]
    values.extend(v for v in document.get("format", {}).values() if isinstance(v, str))
    for node in document["nodes"]:
        values.extend((node["text"], node["number_label"] or ""))
        values.extend(v for v in node.get("format", {}).values() if isinstance(v, str))
        if node["asset"]:
            values.append(node["asset"]["alt_text"])
    for value in values:
        match = _PRIVATE_TEXT.search(value)
        if match:
            raise DraftValidationError(f"public text contains private marker: {match.group()}")


def _check_hierarchy(document):
    nodes = node_map(document)
    if len(nodes) != len(document["nodes"]):
        raise DraftValidationError("node_id values must be unique")
    roots = [node for node in document["nodes"] if node["parent_id"] is None]
    if not roots or any(root["kind"] != "section" for root in roots):
        raise DraftValidationError("top-level nodes must be section roots")
    root_orders = [root["order"] for root in roots]
    if len(set(root_orders)) != len(root_orders):
        raise DraftValidationError("top-level section order values must be unique")
    children = {node_id: [] for node_id in nodes}
    for node in document["nodes"]:
        parent_id = node["parent_id"]
        if parent_id is None:
            continue
        if parent_id not in nodes or parent_id == node["node_id"]:
            raise DraftValidationError(f"invalid parent_id for {node['node_id']}")
        if nodes[parent_id]["kind"] not in _PARENTS[node["kind"]]:
            raise DraftValidationError(f"invalid parent kind for {node['node_id']}")
        children[parent_id].append(node)
    for siblings in children.values():
        orders = [node["order"] for node in siblings]
        if len(set(orders)) != len(orders):
            raise DraftValidationError("sibling order values must be unique")
    visited = set()

    def visit(node_id):
        if node_id in visited:
            raise DraftValidationError("node hierarchy contains a cycle")
        visited.add(node_id)
        for child in children[node_id]:
            visit(child["node_id"])

    for root in roots:
        visit(root["node_id"])
    if visited != set(nodes):
        raise DraftValidationError("all nodes must be reachable from a root")


def _check_assets(document):
    for node in document["nodes"]:
        if node["kind"] != "image" and node["asset"] is not None:
            raise DraftValidationError("only image nodes may reference an asset")


_PAPER_KEYS = frozenset({'schema_version', 'mode', 'revision', 'title', 'status', 'completeness_issues', 'nodes', 'format', 'listening'})


def normalize_paper(value):
    """Keep only the PaperContentRevision surface; model metadata is not public content.

    Private/answer markers are still rejected by ``validate_document``, so this never
    silently discards unsafe fields that would leak answers into the student paper.
    """
    if not isinstance(value, dict):
        return value
    return {key: value[key] for key in _PAPER_KEYS if key in value}


def validate_document(document):
    """Return a valid document or raise ``DraftValidationError``."""
    schema_validate(document, _CONTENT_SCHEMA)
    _check_public_text(document)
    _check_hierarchy(document)
    _check_assets(document)
    return document


def public_document(document):
    """Return an isolated public copy; never silently discard unsafe fields."""
    return deepcopy(validate_document(document))


def validate_paper(document):
    """Repository boundary alias returning a normalized, isolated copy."""
    return public_document(document)


def node_hashes(document):
    """Stable semantic hashes used to prove unrelated nodes did not change."""
    validate_document(document)
    return {
        node["node_id"]: hashlib.sha256(
            json.dumps(node, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            .encode("utf-8")
        ).hexdigest()
        for node in document["nodes"]
    }
