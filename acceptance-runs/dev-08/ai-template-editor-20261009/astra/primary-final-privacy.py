import json,urllib.request,collections
from pathlib import Path
out=Path(__file__).parent;tid='db1498af-ec58-4119-aa3a-0ff997f400ef'
def get(path):return json.load(urllib.request.urlopen('http://127.0.0.1:8018/v1/exams/'+path))
d=get('template-documents/'+tid+'/draft');a=get('templates/'+tid+'/answers?draft_version='+str(d['draft_version']));doc=d['document'];old=json.loads((out/'main-pro-v3-source-answer-audit.json').read_text());original_answers={x for b in old['answer_bindings'] for x in b['source_ids']}
ledger=doc['source_handling'];pub={x['source_id'] for x in ledger if x['disposition']=='document'};priv={x['source_id'] for x in ledger if x['disposition']=='answer'}
r={'template_id':tid,'draft_version':d['draft_version'],'source_count':len(ledger),'source_unique':len({x['source_id'] for x in ledger})==len(ledger),'dispositions':dict(collections.Counter(x['disposition'] for x in ledger)),'original_answer_sources_preserved_private':original_answers<=priv,'original_answers_public_overlap':sorted(original_answers&pub),'public_private_overlap':sorted(pub&priv),'unresolved_count':len(doc['unresolved']),'private_endpoint_keys':sorted(a),'public_draft_top_keys':sorted(d),'teacher_review_note':'Teacher classified page1/9/10/11 as public layout fallback,12/13 and answer heading private;2..8 duplicate previews excluded after visual comparison. AI initial result retained independently.'}
(out/'primary-final-privacy.json').write_text(json.dumps(r,ensure_ascii=False,indent=2));print(json.dumps(r,ensure_ascii=False,indent=2))
