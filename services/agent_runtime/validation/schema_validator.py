"""Schema validator for generated candidates and public projections.

Uses jsonschema to validate outputs against contracts/*.schema.json. Engine-neutral.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any
import jsonschema
from tools.template_parse_schema import template_parse_schema
from tools.template_parse_mapping_schema import template_parse_mapping_schema

ROOT = Path(__file__).resolve().parents[3]
CONTRACTS_DIR = ROOT / "contracts"

class SchemaValidationError(ValueError):
    """Raised when generated output violates schema invariants."""

def load_schema(schema_filename: str) -> dict[str, Any]:
    schema_path = CONTRACTS_DIR / schema_filename
    if not schema_path.is_file():
        raise FileNotFoundError(f"Schema not found: {schema_path}")
    return json.loads(schema_path.read_text(encoding="utf-8"))

def validate_candidate(data: dict[str, Any]) -> None:
    """Validate full candidate structure (public + private answers)."""
    schema = load_schema("candidate.schema.json")
    try:
        jsonschema.validate(instance=data, schema=schema)
    except jsonschema.ValidationError as err:
        error = SchemaValidationError(f"GeneratedCandidate invalid: {err.validator} at path {list(err.path)}")
        error.diagnostic_code = f"{err.validator}:" + "/".join(map(str, err.absolute_schema_path))
        raise error from err

def validate_public_question(data: dict[str, Any]) -> None:
    """Validate public question projection (must not contain private answers)."""
    schema = load_schema("public-question.schema.json")
    try:
        jsonschema.validate(instance=data, schema=schema)
    except jsonschema.ValidationError as err:
        raise SchemaValidationError(f"PublicQuestion invalid: {err.validator} at path {list(err.path)}") from err


def validate_workbench_command(data: dict[str, Any]) -> dict[str, Any]:
    """Use the same command contract for every engine instead of a second operation list."""
    try:
        jsonschema.validate(data, load_schema("workbench-command-v1.schema.json"))
    except jsonschema.ValidationError as err:
        error = SchemaValidationError("Workbench command violates its contract")
        error.diagnostic_code = f"workbench:{err.validator}"
        raise error from err
    from .workbench_arguments import decode_workbench_arguments
    return decode_workbench_arguments(data["arguments_json"], data["operation"])


def validate_template_parse_result(data: dict[str, Any]) -> None:
    schema = template_parse_schema()
    try:
        jsonschema.validate(instance=data, schema=schema)
    except jsonschema.ValidationError as err:
        raise SchemaValidationError(f"TemplateParseResult invalid at path {list(err.path)}") from err

def validate_template_parse_mapping(data: dict[str, Any]) -> None:
    try:
        jsonschema.validate(instance=data, schema=template_parse_mapping_schema())
    except jsonschema.ValidationError as err:
        raise SchemaValidationError(f"TemplateParseMapping invalid at path {list(err.path)}") from err

def validate_template_structure(data: dict[str, Any]) -> None:
    try:
        from services.workbench.structures import validate_structure
        validate_structure(data)
    except (ValueError, jsonschema.ValidationError) as err:
        detail = getattr(err, "diagnostic_code", type(err).__name__)
        error = SchemaValidationError(f"TemplateStructureV1 invalid: {detail}")
        error.diagnostic_code = f"TemplateStructureV1:{detail}"
        raise error from err


def validate_student_candidate(data: dict[str, Any]) -> None:
    """Reject private data rather than stripping it after generation."""
    try:
        jsonschema.validate(data, load_schema("student-candidate.schema.json"))
    except jsonschema.ValidationError as err:
        error = SchemaValidationError("StudentCandidate violates public-only contract")
        path = "/".join(str(part) for part in err.absolute_path)[:160]
        error.diagnostic_code = f"student:{err.validator}" + (":" + path if path else "")
        raise error from err