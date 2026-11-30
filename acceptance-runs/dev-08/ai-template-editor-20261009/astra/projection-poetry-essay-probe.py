"""Pure independent mixed-title regression; no model, API or database."""
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[4];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from test_template_mixed_projection import document,spec
from services.template_documents.contracts import public_structure
from services.exam.template_structure import safe_template_structure
from services.blueprint.template_slots import build_template_slots
from services.exam.template_constraints import validate_chinese_bindings
source=document();source['sections'][1]['title']='古诗文与写作综合';source['sections'][1]['questions'][1]['kind']='essay'
safe=safe_template_structure(public_structure(source))
config=spec()|{'subject_code':'zh','subject_label':'语文','chinese_config':{'poetry_list':['静夜思'],'writing_prompt':'写一篇生活随笔','theme_prompt':'记一次观察'}}
validate_chinese_bindings(config,safe);slots=build_template_slots(config,safe);essay=next(s for s in slots if s['kind']=='essay')
r={'kind':essay['kind'],'target_topic':essay['target_topic'],'chinese_binding':essay['chinese_binding'],'expected_binding_kind':'essay','passed':essay['chinese_binding'].get('kind')=='essay','note':'No original exam/oracle content used.'}
Path(__file__).with_name('projection-poetry-essay-regression.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n');print(r)
