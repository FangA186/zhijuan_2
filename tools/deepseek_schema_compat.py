"""Rewrite JSON Schema unions into the subset DeepSeek Responses accepts.

DeepSeek rejects `anyOf`/`oneOf` and objects without properties. The provider
schema is relaxed only for supported constructs; the original strict schema is
still applied to the returned JSON by the local validators.
"""
from copy import deepcopy

_DROP = ("properties", "required", "items", "pattern", "const", "minItems",
         "maxItems", "additionalProperties", "oneOf")


def _branch_types(branch):
    kind = branch.get("type")
    if isinstance(kind, list):
        return list(kind)
    return [kind] if isinstance(kind, str) else []


def _merge_unions(node):
    branches = [branch for branch in node.pop("anyOf", []) if isinstance(branch, dict)]
    properties = {}
    types = []
    for branch in branches:
        types.extend(_branch_types(branch))
        if branch.get("type") == "object":
            properties.update(deepcopy(branch.get("properties") or {}))
    for key in _DROP:
        node.pop(key, None)
    unique = list(dict.fromkeys(types))
    if "object" in unique:
        node["type"] = "object"
        node["properties"] = properties or {"value": {"type": "string"}}
    elif "array" in unique:
        node["type"] = "array"
        node["items"] = {"type": "string"}
    elif unique:
        node["type"] = unique if len(unique) > 1 else unique[0]


def for_deepseek(schema):
    """Return a deep copy without anyOf/oneOf and with property-bearing objects."""
    schema = deepcopy(schema)

    def walk(value):
        if isinstance(value, dict):
            if isinstance(value.get("anyOf"), list):
                _merge_unions(value)
            elif isinstance(value.get("oneOf"), list):
                value["anyOf"] = value.pop("oneOf")
                _merge_unions(value)
            for child in list(value.values()):
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(schema)
    return schema
