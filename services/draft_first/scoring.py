"""Structural scoring validation and deterministic, unknown-safe totals."""
from copy import deepcopy
import json
from pathlib import Path

from jsonschema import Draft202012Validator

from .validation import DraftValidationError, node_map, validate_document

_SCHEMA_PATH = (Path(__file__).resolve().parents[2] / "contracts" /
                "scoring-plan-v1.schema.json")
_SCHEMA = json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))


def _schema_validate(plan):
    errors = sorted(Draft202012Validator(_SCHEMA).iter_errors(plan), key=lambda e: e.path)
    if errors:
        error = errors[0]
        path = "$" + "".join(f"[{part!r}]" for part in error.absolute_path)
        raise DraftValidationError(f"{path}: {error.message}")


def _item_map(plan):
    items = {item["item_id"]: item for item in plan["items"]}
    if len(items) != len(plan["items"]):
        raise DraftValidationError("item_id values must be unique")
    return items


def _check_relations(plan, items):
    owners = {}
    for item in plan["items"]:
        for owner in item["owner_node_ids"]:
            if owner in owners:
                raise DraftValidationError(
                    f"owner {owner} is shared by {owners[owner]} and {item['item_id']}"
                )
            owners[owner] = item["item_id"]
        if item["kind"] == "independent" and not item["owner_node_ids"]:
            raise DraftValidationError("independent items require a public owner node")
        parent_id = item["included_in_item_id"]
        if parent_id is not None:
            if parent_id not in items or items[parent_id]["kind"] != "subtotal":
                raise DraftValidationError("included_in_item_id must reference a subtotal")
            if item["kind"] == "bonus":
                raise DraftValidationError("bonus items cannot be folded into a subtotal")
    for item in plan["items"]:
        seen = set()
        current = item
        while current is not None:
            if current["item_id"] in seen:
                raise DraftValidationError("scoring inclusion contains a cycle")
            seen.add(current["item_id"])
            parent_id = current["included_in_item_id"]
            current = items.get(parent_id) if parent_id else None


def validate_scoring_plan(plan, content=None):
    """Validate schema, unique ownership, inclusion acyclicity and bindings."""
    _schema_validate(plan)
    items = _item_map(plan)
    if plan["status"] == "NOT_APPLICABLE" and plan["items"]:
        raise DraftValidationError("NOT_APPLICABLE plans cannot contain scoring items")
    if content is not None:
        validate_document(content)
        if plan["content_revision"] != content["revision"]:
            raise DraftValidationError("scoring content_revision does not match content")
        unknown = set().union(*(set(i["owner_node_ids"]) for i in plan["items"])) - set(node_map(content))
        if unknown:
            raise DraftValidationError(f"owner_node_ids必须来自当前document.nodes的node_id，不是教材目录或source_refs；未知ID: {sorted(unknown)}；允许ID: {sorted(node_map(content))}")
    _check_relations(plan, items)
    return plan


def _known(item):
    return item["status"] == "KNOWN" and item["points_x100"] is not None


def _sum(items):
    if any(not _known(item) for item in items):
        return None
    return sum(item["points_x100"] for item in items)


def _subtotal_diagnostics(plan, items):
    result = {}
    for subtotal in (i for i in plan["items"] if i["kind"] == "subtotal"):
        descendants = []
        pending = [subtotal["item_id"]]
        while pending:
            parent_id = pending.pop()
            children = [i for i in plan["items"] if i["included_in_item_id"] == parent_id]
            pending.extend(i["item_id"] for i in children if i["kind"] == "subtotal")
            descendants.extend(i for i in children if i["kind"] != "subtotal")
        calculated = _sum([i for i in descendants if i["contributes_to_maximum"]])
        declared = subtotal["points_x100"] if _known(subtotal) else None
        result[subtotal["item_id"]] = {
            "declared_x100": declared,
            "calculated_x100": calculated,
            "matches": None if declared is None or calculated is None else declared == calculated,
        }
    return result


def calculate_totals(plan):
    """Calculate leaves once; keep unknowns and bonus explicit."""
    validate_scoring_plan(plan)
    items = _item_map(plan)
    regular = [i for i in plan["items"]
               if i["kind"] in {"question", "independent"} and i["contributes_to_maximum"]]
    bonus = [i for i in plan["items"] if i["kind"] == "bonus"]
    maximum_items = regular + [i for i in bonus if i["contributes_to_maximum"]]
    maximum = _sum(maximum_items)
    target = plan["target_total_score_x100"]
    return {
        "regular_x100": _sum(regular),
        "bonus_x100": _sum(bonus),
        "maximum_x100": maximum,
        "unknown_item_ids": [i["item_id"] for i in plan["items"] if not _known(i)],
        "subtotals": _subtotal_diagnostics(plan, items),
        "target_total_score_x100": target,
        "source_declared_total_score_x100": plan["source_declared_total_score_x100"],
        "target_difference_x100": None if target is None or maximum is None else maximum - target,
    }


def calculate_scores(plan):
    """Repository boundary alias with public, JSON-serializable diagnostics."""
    return calculate_totals(plan)


def _propagate_single_child_subtotals(plan):
    """Deterministically close subtotals that leave exactly one child.

    A known subtotal with a single contributing child leaves no freedom, so the
    child inherits the subtotal value. This is a trusted structural rule, not a
    guess about the teacher's intent; multi-child subtotals stay UNRESOLVED.
    """
    items = {item["item_id"]: item for item in plan["items"]}
    changed = False
    for subtotal in plan["items"]:
        if subtotal["kind"] != "subtotal" or subtotal["points_x100"] is None:
            continue
        children = [item for item in plan["items"]
                    if item["included_in_item_id"] == subtotal["item_id"]
                    and item["kind"] in {"question", "independent"}]
        if len(children) == 1 and children[0]["points_x100"] is None:
            children[0]["points_x100"] = subtotal["points_x100"]
            children[0]["status"] = "KNOWN"
            changed = True
    return items, changed


def apply_scoring_plan(document, plan, current_plan=None):
    """Bind a candidate to current content and allocate the next score revision."""
    validate_document(document)
    candidate = deepcopy(plan)
    if candidate.get("content_revision") != document["revision"]:
        raise DraftValidationError("scoring content_revision does not match content")
    next_revision = 1
    if current_plan is not None:
        validate_scoring_plan(current_plan)
        next_revision = current_plan["revision"] + 1
    candidate["revision"] = next_revision
    validate_scoring_plan(candidate, document)
    _propagate_single_child_subtotals(candidate)
    return candidate
