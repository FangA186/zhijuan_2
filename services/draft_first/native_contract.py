"""Explicit unscored native input contract, separate from scored PublicQuestion."""
import json
from pathlib import Path
from jsonschema import Draft202012Validator

SCHEMA = Path(__file__).resolve().parents[2] / 'contracts/draft-native-question-v1.schema.json'


def validate_draft_native(questions):
    validator = Draft202012Validator(json.loads(SCHEMA.read_text()))
    for question in questions:
        validator.validate(question)
