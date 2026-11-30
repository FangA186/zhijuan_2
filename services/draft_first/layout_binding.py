"""Fail-closed validation of model-supplied reference-layout binding proposals.

A binding maps the frozen reference regions to the current PaperContent nodes. Only a
trusted semantic step may propose one; the model can return a restricted JSON proposal
but never executes paths or mutates storage. Validation here enforces schema conformance,
hash integrity, current-content revision and complete coverage of answerable nodes, so an
incomplete or unknown binding can never silently render as success.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from jsonschema import Draft202012Validator

_CONTRACTS = Path(__file__).resolve().parents[2] / "contracts"
_SCHEMA = json.loads((_CONTRACTS / "draft-layout-binding-v1.schema.json").read_text(encoding="utf-8"))

_ANSWERABLE = {"question", "subquestion"}


def binding_hash(binding):
    value = {key: item for key, item in binding.items() if key != "binding_hash"}
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":")).encode("utf-8")).hexdigest()


def answerable_nodes(content):
    return {node["node_id"] for node in (content or {}).get("nodes", [])
            if node.get("kind") in _ANSWERABLE}


def _check_schema(binding):
    errors = sorted(Draft202012Validator(_SCHEMA).iter_errors(binding), key=lambda e: e.path)
    if errors:
        path = "$" + "".join(f"[{part!r}]" for part in errors[0].absolute_path)
        raise ValueError(f"layout binding invalid at {path}: {errors[0].message}")


def validate_binding_proposal(binding, content):
    """Return the binding if it is schema-valid, hash-consistent and fully covers content."""
    if not isinstance(binding, dict):
        raise ValueError("layout binding must be an object")
    _check_schema(binding)
    if binding.get("binding_hash") and binding["binding_hash"] != binding_hash(binding):
        raise ValueError("binding_hash does not match the proposal")
    expected = (content or {}).get("revision")
    if binding.get("content_revision") != expected:
        raise ValueError("binding content_revision does not match current content")
    mapped = set()
    for item in binding.get("mapping", {}).get("question_nodes", []):
        node_id = item.get("node_id")
        if not node_id or node_id in mapped:
            raise ValueError(f"duplicate or missing question node binding: {node_id!r}")
        mapped.add(node_id)
    unknown = mapped - answerable_nodes(content)
    if unknown:
        raise ValueError(f"binding references unknown answerable nodes: {sorted(unknown)}")
    missing = answerable_nodes(content) - mapped
    if missing:
        raise ValueError(f"unmapped answerable nodes: {sorted(missing)}")
    return binding


def sealed_binding(proposal):
    """Attach a deterministic ``binding_hash`` to a validated proposal."""
    proposal = {key: item for key, item in proposal.items() if key != "binding_hash"}
    return {**proposal, "binding_hash": binding_hash(proposal)}