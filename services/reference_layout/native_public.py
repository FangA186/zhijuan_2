"""Enumerate public semantic atoms without accepting arbitrary dictionary paths."""
import json
from pathlib import Path

import jsonschema

SCHEMA = Path(__file__).resolve().parents[2] / 'contracts/public-question.schema.json'


def public_atoms(questions):
    schema = json.loads(SCHEMA.read_text())
    validator = jsonschema.Draft202012Validator(schema)
    atoms, seen = {}, set()

    def blocks(items, prefix):
        for index, block in enumerate(items):
            key = f'{prefix}/{index}'
            kind = block['type']
            if kind == 'text':
                atoms[key] = ('text', block['text'])
            elif kind == 'table':
                for column, value in enumerate(block.get('headers', [])):
                    atoms[f'{key}/header/{column}'] = ('text', value)
                for row, cells in enumerate(block['rows']):
                    for column, value in enumerate(cells):
                        atoms[f'{key}/cell/{row}/{column}'] = ('text', value)
            elif kind == 'asset':
                atoms[key] = ('asset', block)
            else:
                raise ValueError(f'NATIVE_BLOCK_UNSUPPORTED: {kind}')

    def visit(question):
        identifier = question['local_id']
        if '/' in identifier:
            raise ValueError('NATIVE_QUESTION_IDENTIFIER_UNSUPPORTED')
        if identifier in seen:
            raise ValueError('NATIVE_QUESTION_DUPLICATE')
        seen.add(identifier)
        blocks(question['prompt'], f'{identifier}/prompt')
        option_ids = set()
        for option in question['options']:
            if '/' in option['id']:
                raise ValueError('NATIVE_OPTION_IDENTIFIER_UNSUPPORTED')
            if option['id'] in option_ids:
                raise ValueError('NATIVE_OPTION_DUPLICATE')
            option_ids.add(option['id'])
            blocks(option['content'], f'{identifier}/option/{option["id"]}')
        for child in question['children']:
            visit(child)

    for question in questions:
        validator.validate(question)
        visit(question)
    return atoms
