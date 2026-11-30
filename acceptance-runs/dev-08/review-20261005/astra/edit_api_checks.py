"""Actual API edits to the named acceptance server; never approves or calls a model."""
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import urllib.error
import urllib.request

API = 'http://127.0.0.1:8018/v1/exams/current'
OUT = Path(__file__).resolve().parent
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def call(method, path, value=None, token=None):
    headers = {'Content-Type': 'application/json'}
    if token is not None:
        headers['If-Match'] = token
    request = urllib.request.Request(API + path, method=method, headers=headers,
        data=json.dumps(value, ensure_ascii=False).encode() if value is not None else None)
    try:
        with OPENER.open(request, timeout=30) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def main():
    if sys.argv[1:] != ['--runtime-ready']:
        raise SystemExit('Only run after root confirms the isolated runtime')
    destination = OUT / 'actual-edit-api.json'
    if destination.exists():
        raise SystemExit('Evidence already exists; do not blindly repeat a mutation')
    status, candidates = call('GET', '/questions')
    assert status == 200 and len(candidates) >= 2
    original = deepcopy(next(c for c in candidates if c['public']['kind'] == 'material_group'))
    local_id, token = original['public']['local_id'], original['edit_revision']
    status, old_checks = call('GET', '/validation')
    assert status == 200
    record = {'executor': 'GPT-6-Astra', 'at': datetime.now(timezone.utc).isoformat(),
              'model_calls': 0, 'api': API, 'checks': [], 'old_check': old_checks[local_id]}
    path = '/questions/' + local_id
    def check(name, expected, response):
        code, body = response
        record['checks'].append({'name': name, 'status': 'PASS' if code == expected else 'FAIL',
                                 'expected_http': expected, 'actual_http': code,
                                 'error': body if code >= 400 else None})
        destination.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n')
        assert code == expected, (name, code)
        return body
    check('missing If-Match rejected', 428, call('PUT', path, original))
    check('invalid If-Match rejected', 422, call('PUT', path, original, 'invalid'))
    other = next(c for c in candidates if c['public']['local_id'] != local_id)
    check('another result token rejected', 412, call('PUT', path, original, other['edit_revision']))
    broken = deepcopy(original)
    broken['public']['children'][0]['score_x100'] += 100
    check('frozen child score mutation rejected', 422, call('PUT', path, broken, token))
    changed = deepcopy(original)
    changed['public']['prompt'].append({'type': 'text', 'text': '【验收教师备注】请依据材料作答。'})
    changed['public']['children'][0]['prompt'].append({'type': 'text', 'text': '请简要说明依据。'})
    answer = changed['private']['answers'][0]
    answer['solution'].append({'type': 'text', 'text': '验收教师说明：意思相近且符合材料即可。'})
    answer['rubric'][0]['description'] += '；意思相近且符合材料亦可。'
    saved = check('material child answer rubric saved atomically', 200, call('PUT', path, changed, token))
    assert saved['edit_revision'] != token
    check('stale token cannot overwrite new version', 412, call('PUT', path, original, token))
    status, reloaded = call('GET', '/questions')
    assert status == 200
    actual = next(c for c in reloaded if c['public']['local_id'] == local_id)
    assert actual == saved
    status, validations = call('GET', '/validation')
    assert status == 200
    fresh = validations[local_id]
    checks = {c['rule_id']: c['status'] for c in fresh['rule_checks']}
    assert fresh['revision']['question_revision_id'] != old_checks[local_id]['revision']['question_revision_id']
    assert fresh['evidence_hash'] != old_checks[local_id]['evidence_hash']
    assert fresh['content_hash'] != old_checks[local_id]['content_hash']
    assert not fresh.get('blind_evidence') and not fresh.get('reviewer_report')
    assert checks['STRUCTURE'] == 'PASS' and checks['BLIND_COMPARISON'] == 'REVIEW'
    record.update(new_check=fresh, old_edit_revision=token, new_edit_revision=saved['edit_revision'],
                  readback_equal=True, old_model_evidence_removed=True,
                  semantic_revalidation='NOT_IMPLEMENTED: deterministic checks only', status='PASS')
    (OUT / 'edited-candidate-original.json').write_text(json.dumps(original, ensure_ascii=False, indent=2)+'\n')
    destination.write_text(json.dumps(record, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps({k: record[k] for k in ('status', 'checks', 'semantic_revalidation')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
