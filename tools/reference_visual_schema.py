"""Wire-only coverage for private reference page images."""
def add_visual_readings(schema, context):
    rows = context.get('reference_page_images')
    if not rows:
        return schema
    schema['properties']['visual_readings'] = {
        'type': 'array', 'minItems': len(rows), 'maxItems': len(rows),
        'items': {'type': 'object', 'additionalProperties': False,
                  'required': ['source_id', 'status', 'question_ids'],
                  'properties': {
                      'source_id': {'type': 'string', 'enum': [r['source_id'] for r in rows]},
                      'status': {'type': 'string', 'enum': ['read', 'unreadable', 'ambiguous']},
                      'question_ids': {'type': 'array', 'items': {'type': 'string'}, 'uniqueItems': True}}}}
    schema['required'] = [*schema['required'], 'visual_readings']
    return schema
