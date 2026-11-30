"""Compile the authorized native Word into private anchors and safe author contracts."""
import argparse
import json
from pathlib import Path

from services.reference_layout.native_contract import build_contract
from services.reference_layout.native_model import analyze


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('source')
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    model, _ = analyze(Path(args.source))
    schema, brief = build_contract(model)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    for filename, value in [('private-anchors.json', model), ('author.schema.json', schema),
                            ('author-safe-brief.json', brief)]:
        (out / filename).write_text(json.dumps(value, ensure_ascii=False, indent=2))
    print(json.dumps({'content_slots': len(schema['properties']['slots']['required']),
                      'student_images': len(model['student_image_ids']), 'boundary': model['boundary']}))


if __name__ == '__main__':
    main()
