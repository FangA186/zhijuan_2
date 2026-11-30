"""Confirm an existing synthetic modern-reading template; does not call a model."""
import copy
import json
from pathlib import Path
import urllib.request

OUT = Path(__file__).resolve().parent
DEST = OUT / 'modern-prepared.json'
API = 'http://127.0.0.1:8018/v1/exams'
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def call(method, path, data=None, etag=None):
    headers = {'Content-Type': 'application/json'}
    if etag:
        headers['If-Match'] = etag
    request = urllib.request.Request(API + path, method=method, headers=headers,
        data=json.dumps(data, ensure_ascii=False).encode() if data is not None else None)
    with OPENER.open(request, timeout=30) as response:
        return response.status, response.headers.get('ETag'), json.load(response)


if DEST.exists():
    raise SystemExit('Preparation exists; inspect state before repeating')
_, _, template = call('GET', '/templates/19742895-ba83-4a4e-a0bf-d06b9ed80aa3')
assert template['complete'] is True
section = template['structure']['sections'][0]
section_id = section['section_id']
correction = {'structure': {'title': 'Astra 现代文原创材料验收模板', 'duration_minutes': 15,
    'total_score_x100': 400, 'sections': [{'section_id': section_id, 'title': section['title'],
        'count': 2, 'item_scores_x100': [200, 200], 'slots': [
            {'slot_id': f'{section_id}:slot:{index}', 'order': index, 'question_type': 'short_answer',
             'score_x100': 200, 'material_group_id': f'mg_{section_id}_1'} for index in (1, 2)]}]}}
request = {'template_version': template['template_version'], 'structure_version': template['structure_version'],
           'target_region': template['target_region'], 'corrections': correction,
           'source_completeness_acknowledged': True}
_, _, confirmation = call('POST', f"/templates/{template['template_id']}/confirm", request)
_, old_etag, original_spec = call('GET', '/current/spec')
spec = copy.deepcopy(original_spec)
spec.update(title='DEV-08 Astra 现代文原创材料独立验收', duration_minutes=15, total_score_x100=400,
    chinese_config={'poetry_list': [], 'theme_prompt': '原创现代记叙文，校园图书角志愿服务，体现责任与合作；不得改用古诗文材料。', 'writing_prompt': ''})
spec['confirmed_template'] = {key: confirmation[key] for key in
    ('template_id', 'template_version', 'structure_version', 'confirmation_id', 'target_region')}
spec['sections'] = [{'id': section_id, 'title': section['title'], 'question_type': 'material_group',
    'count': 2, 'score_each_x100': 200, 'item_scores_x100': [200, 200], 'total_score_x100': 400, 'topics': []}]
_, new_etag, saved = call('PUT', '/current/spec', spec, old_etag)
_, _, plan = call('GET', '/current/plans/current')
_, _, questions = call('GET', '/current/questions')
record = {'executor': 'GPT-6-Astra', 'model_calls': 0, 'template_id': template['template_id'],
          'confirmation': confirmation, 'old_etag': old_etag, 'new_etag': new_etag,
          'spec': saved, 'old_plan_invalidated': not plan.get('confirmed'),
          'old_questions_hidden': questions == [], 'source_kind': 'synthetic_uploaded_pdf_not_network_candidate'}
DEST.write_text(json.dumps(record, ensure_ascii=False, indent=2)+'\n')
print({key:record[key] for key in ('template_id','old_etag','new_etag','old_plan_invalidated','old_questions_hidden')})
assert record['old_plan_invalidated'] and record['old_questions_hidden']
