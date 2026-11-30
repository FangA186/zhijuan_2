"""Explicit new acceptance upload of the authorized original; never auto-retries."""
import base64
import hashlib
import json
from pathlib import Path
import sys
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
BASE = 'http://127.0.0.1:8018/v1/exams'
ORIGINAL_ID = 'c0fa0902-a942-4baf-8da0-922227acb003'
SOURCE = ROOT / 'acceptance-runs/dev-08/runtime-data' / ORIGINAL_ID / 'e9dd33ee-1e03-42bd-8517-8d666dbe1cde.docx'
KEY = 'dev08-ai-primary-20261009-compact-map-v1'


def main():
    data = SOURCE.read_bytes()
    assert hashlib.sha256(data).hexdigest() == '8168a43208b83085fd01c0a025d3801352c4cf4e357eb3788ba1f193eaec454b'
    with urllib.request.urlopen(f'{BASE}/templates/{ORIGINAL_ID}', timeout=15) as response:
        original = json.load(response)
    context = {key: original[key] for key in ('target_region', 'curriculum', 'purpose')}
    context['curriculum'] = {key: original['curriculum'][key]
                             for key in ('textbook_id', 'subject', 'grade', 'volume')}
    context['source_region'] = original.get('source_region')
    if sys.argv[1:] != ['--run-authorized']:
        print(json.dumps({'mode': 'read-only-preflight', 'source_bytes': len(data),
            'curriculum': context['curriculum'], 'target_region': context['target_region']}, ensure_ascii=False))
        return
    marker = OUT / 'live-primary-compact-start.json'
    if marker.exists():
        raise RuntimeError('Existing request evidence found; inspect it instead of repeating a charged action')
    payload = {**context, 'files': [{'filename': '四年级上册语文第一单元质量检测卷1.docx',
                                   'content_base64': base64.b64encode(data).decode()}]}
    request = urllib.request.Request(f'{BASE}/templates/upload',
        data=json.dumps(payload, ensure_ascii=False).encode(), method='POST',
        headers={'Content-Type': 'application/json', 'Idempotency-Key': KEY})
    # Preserve admission intent before the HTTP call so an interrupted client cannot silently repeat it.
    marker.write_text(json.dumps({'request_key': KEY, 'client_status': 'DISPATCHING'}))
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = {'http_status': response.status, 'request_key': KEY, **json.load(response)}
    except urllib.error.HTTPError as error:
        result = {'request_key': KEY, 'http_status': error.code, 'client_status': 'HTTP_REJECTED'}
        marker.write_text(json.dumps(result))
        raise
    except Exception:
        marker.write_text(json.dumps({'request_key': KEY, 'client_status': 'UNKNOWN_READ_SERVER_BEFORE_RETRY'}))
        raise
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
