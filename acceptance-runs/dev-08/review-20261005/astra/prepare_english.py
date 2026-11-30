"""Prepare a real catalog OCR-backed English spec; no model calls."""
import copy
import json
from pathlib import Path
import urllib.request

OUT = Path(__file__).resolve().parent
DEST = OUT / 'english-prepared.json'
ORIGIN = 'http://127.0.0.1:8018/v1'
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def call(method, path, data=None, etag=None):
    headers = {'Content-Type': 'application/json'}
    if etag:
        headers['If-Match'] = etag
    request = urllib.request.Request(ORIGIN + path, method=method, headers=headers,
        data=json.dumps(data, ensure_ascii=False).encode() if data is not None else None)
    with OPENER.open(request, timeout=60) as response:
        return response.status, response.headers.get('ETag'), json.load(response)


if DEST.exists():
    raise SystemExit('Preparation exists; inspect state before repeating')
_, _, template = call('GET', '/exams/templates/06b7e095-618d-4469-b085-2127e76df002')
book = template['curriculum']['textbook_id']
_, _, vocab = call('GET', f'/curriculum/materials/{book}/vocab')
_, _, confirmation = call('POST', f"/exams/templates/{template['template_id']}/confirm", {
    'template_version': template['template_version'], 'structure_version': template['structure_version'],
    'target_region': template['target_region'], 'source_completeness_acknowledged': True})
_, old_etag, old_spec = call('GET', '/exams/current/spec')
spec = copy.deepcopy(old_spec)
spec.pop('chinese_config', None)
spec.update(title='DEV-08 Astra 英语词汇范围真实小场景', stage='senior', stage_year=1, grade_label='高一',
    subject_code='english', subject_label='英语', textbook='沪外教版', module='必修 第一册',
    material_id=book, duration_minutes=5, total_score_x100=200,
    english_config={'active_vocab_images':[vocab['images'][0]], 'is_vocab_customized':True,
        'passage_themes':['校园志愿服务'],
        'theme_prompt':'Create one English multiple-choice item about students helping in a school library. Use the selected vocabulary as scope guidance. No listening task.'})
spec['taught_scope'].update(topics=[], scope_confirmed=True)
spec['confirmed_template'] = {key: confirmation[key] for key in
    ('template_id', 'template_version', 'structure_version', 'confirmation_id', 'target_region')}
section = template['structure']['sections'][0]
spec['sections'] = [{'id':section['section_id'], 'title':section['title'], 'question_type':'single_choice',
    'count':1, 'score_each_x100':200, 'item_scores_x100':[200], 'total_score_x100':200, 'topics':[]}]
_, etag, saved = call('PUT', '/exams/current/spec', spec, old_etag)
constraints = saved['english_constraints']
record = {'executor':'GPT-6-Astra', 'model_calls':0, 'template_id':template['template_id'],
    'confirmation':confirmation, 'old_etag':old_etag, 'new_etag':etag, 'spec':saved,
    'real_ocr':True, 'word_count':len(constraints['allowed_vocabulary']),
    'constraints_hash':constraints['constraints_hash'], 'pages':constraints['pages'],
    'source_kind':'synthetic_uploaded_docx_not_network_candidate'}
DEST.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')
print({key:record[key] for key in ('template_id','old_etag','new_etag','word_count','constraints_hash')})
assert len(constraints['pages'])==1 and constraints['requires_manual_review']
