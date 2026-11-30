"""A synthetic, one-call Hermes diagnostic, never a replay or a paper result."""
import argparse
import base64
import hashlib
import io
import random
import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import jsonschema

from services.api.settings import settings
from services.hermes_adapter.run_request import build_run_body
from reference_code.adapter_contract import RunRequest
from tools.live_budget_responses import output_schema

PATH = Path(__file__).with_name('semantic-schema-only.json')
VISION = ()
PADDING = ''
EXPECTED = {
    'schema_version': 1, 'source_sha256': '0' * 64,
    'bindings': [{'paragraph_id': 'xml-p1', 'action': 'replace',
                  'selectors': ['q1/prompt/0'], 'images': [], 'answer_space_for': None}],
    'asset_semantics': [], 'student_section_id': None,
    'component_roles': [{'selector': 'q1/prompt/0', 'role': 'question_stem', 'label_owner_id': None}],
}


def create(client):
    if PATH.exists():
        raise RuntimeError('Probe already admitted or outcome uncertain; use GET only')
    jsonschema.validate(EXPECTED, output_schema('template_semantic_rebind'))
    key = str(uuid.uuid4())
    ref = 'diagnostic-semantic-schema-' + key
    request = RunRequest(
        task_ref=ref, provider='custom:totokens', model_id='gpt-6.1-sol',
        role='template_semantic_rebind',
        input_payload={'skill_instructions': 'Connectivity and strict-schema diagnostic only. '
                       'No exam document or business action is involved. Synthetic noise images and whitespace test transport only. Return the supplied expected object exactly; do not describe images.',
                       'input': {'expected_diagnostic_object': EXPECTED, 'synthetic_transport_padding': PADDING}},
        schema_name='native_semantic_rebind_v1', skill_bundle_hash='', policy_hash='', max_iterations=1,
        deadline_utc=(datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat(),
        capability_grant_ref='isolated-local-template-parser-no-tools', vision_inputs=VISION)
    body = build_run_body(request)
    record = {'idempotency_key': key, 'task_ref': ref, 'model': body['model'],
              'body_bytes': len(json.dumps(body, ensure_ascii=False).encode()), 'image_count': len(VISION), 'padding_bytes': len(PADDING),
              'purpose': 'six-image transport synthetic probe; not f35 replay' if VISION else 'schema-only synthetic probe; not f35 replay', 'admission_pending': True}
    PATH.write_text(json.dumps(record, indent=2))
    response = client.post(os.environ['HERMES_TEMPLATE_PARSER_API_BASE_URL'].rstrip('/') + '/v1/runs',
        headers={'Authorization': 'Bearer ' + os.environ['HERMES_TEMPLATE_PARSER_API_KEY'],
                 'Idempotency-Key': key}, json=body)
    record.update(admission_http=response.status_code)
    if response.status_code in (200, 202):
        data = response.json()
        record['run_id'] = data.get('run_id') or data.get('id')
    PATH.write_text(json.dumps(record, indent=2))
    return record


def read(client):
    record = json.loads(PATH.read_text())
    if not record.get('run_id'):
        raise RuntimeError('No confirmed run; never automatically resubmit')
    response = client.get(os.environ['HERMES_TEMPLATE_PARSER_API_BASE_URL'].rstrip('/') +
        '/v1/runs/' + record['run_id'],
        headers={'Authorization': 'Bearer ' + os.environ['HERMES_TEMPLATE_PARSER_API_KEY']})
    state = response.json()
    record.update({k: state.get(k) for k in ('model', 'status', 'completed', 'partial', 'usage')})
    error = state.get('error')
    record['error_category'] = ('missing_terminal' if isinstance(error, str) and 'terminal response' in error
                                else 'native_failure' if error else None)
    if state.get('status') == 'completed':
        try:
            value = json.loads(state.get('output') or '{}')
            jsonschema.validate(value, output_schema('template_semantic_rebind'))
            record['valid_schema'] = True
            record['matches_expected'] = value == EXPECTED
        except (ValueError, TypeError, jsonschema.ValidationError):
            record['valid_schema'] = False
    PATH.write_text(json.dumps(record, indent=2))
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--create', action='store_true')
    parser.add_argument('--six-images', action='store_true')
    args = parser.parse_args()
    if args.six_images:
        from PIL import Image
        PATH = PATH.with_name('semantic-six-synthetic-images.json')
        PADDING = ' ' * 140000
        images = []
        for index in range(6):
            stream = io.BytesIO()
            Image.frombytes('RGB', (64, 64), random.Random(index).randbytes(64 * 64 * 3)).save(stream, format='PNG')
            data = stream.getvalue()
            images.append({'paragraph_id': 'xml-p1', 'relationship_id': 'rIdDiagnostic' + str(index),
                           'sha256': hashlib.sha256(data).hexdigest(), 'media_type': 'image/png',
                           'data_base64': base64.b64encode(data).decode()})
        VISION = tuple(images)
    with httpx.Client(trust_env=False, timeout=30) as client:
        print(json.dumps(create(client) if args.create else read(client)))
