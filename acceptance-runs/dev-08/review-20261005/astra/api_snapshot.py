"""Read-only isolated API acceptance snapshot; no model calls or mutations."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import urllib.error
import urllib.request

BASE = 'http://127.0.0.1:8018/v1/exams'
OUT = Path(__file__).resolve().parent
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def call(path):
    try:
        with OPENER.open(BASE + path, timeout=20) as response:
            return response.status, response.headers.get('ETag'), json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, None, json.load(error)


def question_summary(candidate):
    public = candidate['public']
    return {'local_id': public['local_id'], 'kind': public['kind'],
            'children': [c['local_id'] for c in public.get('children', [])],
            'edit_revision': candidate.get('edit_revision'), 'candidate_hash': digest(candidate),
            'public_hash': digest(public), 'private_hash': digest(candidate.get('private'))}


def main():
    name = sys.argv[1]
    path = OUT / name
    if path.exists() or path.parent != OUT or path.suffix != '.json':
        raise SystemExit('Use a new local JSON filename')
    result = {'executor': 'GPT-6-Astra', 'observed_at': datetime.now(timezone.utc).isoformat(),
              'model_calls': 0, 'mutations': 0, 'api': BASE, 'responses': {}}
    for endpoint in ('/current/spec', '/current/plans/current', '/current/questions',
                     '/current/validation', '/current/adjudications',
                     '/current/generation-jobs/current', '/templates/current-selection'):
        status, etag, value = call(endpoint)
        summary = {'http_status': status, 'etag': etag}
        if status != 200:
            summary['error'] = value
        elif endpoint.endswith('/questions'):
            summary['candidates'] = [question_summary(c) for c in value]
        elif endpoint.endswith('/validation'):
            summary['validation'] = {k: {key: v.get(key) for key in (
                'overall_status', 'revision', 'content_hash', 'evidence_hash')} | {
                'checks': [{'rule_id': c.get('rule_id'), 'status': c.get('status'),
                            'manual_allowed': c.get('manual_allowed')} for c in v.get('rule_checks', [])],
                'has_blind_evidence': bool(v.get('blind_evidence')),
                'has_reviewer_report': bool(v.get('reviewer_report'))} for k, v in value.items()}
        elif endpoint.endswith('/adjudications'):
            summary['adjudication_count'] = len(value)
            summary['items'] = list(value)
        elif endpoint.endswith('/generation-jobs/current'):
            summary['job'] = {k: value.get(k) for k in ('job_id', 'job_kind', 'status', 'version',
                'revision', 'spec_revision', 'tokens_used', 'tokens_used_known', 'usage_status')}
            summary['slots'] = [{k: s.get(k) for k in ('slot_id', 'kind', 'status', 'score_x100')}
                                for s in value.get('slots', [])]
        else:
            summary['state'] = {k: value.get(k) for k in ('title', 'subject_code', 'material_id',
                'spec_revision', 'plan_id', 'revision', 'confirmed', 'plan_hash', 'template_id',
                'template_version', 'structure_version', 'confirmation_id', 'target_region')}
        result['responses'][endpoint] = summary
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
