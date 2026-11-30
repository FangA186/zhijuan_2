"""Independent fresh-code checks and one non-billing versioned API revalidation."""
from copy import deepcopy
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT))
from services.exam.english_constraints import english_scope_check
from services.exam.english_vocabulary import out_of_scope_choice_words
from edit_api_checks import call

OUT=Path(__file__).resolve().parent
source=json.loads((OUT/'english-content-and-checks.json').read_text())
original=source['candidates'][0]
spec=json.loads((OUT/'english-prepared.json').read_text())['spec']
checks=[]
actual=english_scope_check(spec,original)
checks.append({'name':'original real careless sample rejected','status':'PASS' if actual[0]=='FAIL' and 'careless' in actual[1] else 'FAIL','actual':actual})
for name,words,selected,allowed in [
    ('registered regular form',['work','worked','working','works'],1,['work']),
    ('registered irregular go',['go','went','gone','going'],1,['go']),
    ('registered irregular do',['do','did','does','doing'],1,['do']),
    ('function word',['a','an','the','this'],2,['book']),
    ('sentence choices',['helped the reader','read the book','closed the door','held the box'],0,['help']),
]:
    candidate=deepcopy(original)
    for option,word in zip(candidate['public']['options'],words):
        option['content']=[{'type':'text','text':word}]
    candidate['private']['answers'][0]['correct_option_ids']=[candidate['public']['options'][selected]['id']]
    outside=out_of_scope_choice_words(candidate,allowed)
    checks.append({'name':name,'status':'PASS' if outside==[] else 'FAIL','out_of_scope':outside,
                   'meaning':'Uncertain forms remain REVIEW, not automatically PASS'})
assert all(c['status']=='PASS' for c in checks)
result={'executor':'gpt-6-astra high','status':'PASS','fresh_code_checks':checks,
        'model_calls':0,'scope':'Single-word choices only; narrow guard, not general morphology or teaching proof'}
code,candidates=call('GET','/questions')
assert code==200 and len(candidates)==1
before=candidates[0]
code,saved=call('PUT','/questions/q01',before,before['edit_revision'])
assert code==200,code
code,validations=call('GET','/validation')
assert code==200
validation=validations['q01']
rule=next(c for c in validation['rule_checks'] if c['rule_id']=='ENGLISH_VOCAB_SCOPE')
assert validation['overall_status']=='FAIL' and rule['status']=='FAIL' and rule['manual_allowed'] is False
assert saved['edit_revision']!=before['edit_revision']
assert not validation.get('blind_evidence') and not validation.get('reviewer_report')
result['live_http']={'status':'PASS','put_status':200,'old_token':before['edit_revision'],
    'new_token':saved['edit_revision'],'validation_status':validation['overall_status'],
    'checker_version':validation['checker_version'],'revision':validation['revision'],
    'scope_rule':rule,'old_model_evidence_removed':True,
    'design':'Editing remains saveable; deterministic scope FAIL blocks clearance. Old run receipts unchanged.'}
(OUT/'english-guard-final-verdict.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False,indent=2))
