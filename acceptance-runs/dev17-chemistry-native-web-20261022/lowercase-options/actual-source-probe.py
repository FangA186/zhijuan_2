"""Isolated actual p197 with synthetic public figures; no model or DB access."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
import hashlib
import json
import tempfile
from unittest.mock import patch
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as ET
from services import diagram_assets
from services.reference_layout.native_manifest import source_tree, compile_native_manifest
from services.reference_layout.native_model import NS,q,parts
from services.reference_layout.native_fixed_option_labels import source_fixed_option_candidates
from services.reference_layout.native_render import render_native_public
from services.workbench.native_initial_choices import validate_initial_choices
from tests.test_native_public_renderer import question

root_path=Path(__file__).resolve().parent
source_path=root_path.parent/'normalization-equivalent.docx'
original=source_path.read_bytes()
root,ps=source_tree(original)
p=deepcopy(ps['xml-p197'])
hints=source_fixed_option_candidates(p)
assert [x['option_id'] for x in hints]==list('abc')
assert len(parts(p))==4
body=root.find('w:body',NS)
geometry=deepcopy(body.find(q('sectPr')))
for child in list(body):body.remove(child)
body.append(p)
stem=ET.SubElement(body,q('p'))
ET.SubElement(ET.SubElement(stem,q('r')),q('t')).text='OFFLINE_SOURCE_STEM'
if geometry is not None:body.append(geometry)
with ZipFile(BytesIO(original)) as archive:entries={n:archive.read(n) for n in archive.namelist()}
entries['word/document.xml']=ET.tostring(root)
buffer=BytesIO()
with ZipFile(buffer,'w',ZIP_DEFLATED) as archive:
    for name,data in entries.items():archive.writestr(name,data)
raw=buffer.getvalue()
structure={'sections':[{'questions':[{'id':'q21.4','kind':'multiple_choice'}]}]}
bindings=[{'paragraph_id':'xml-p1','action':'replace','selectors':[None]*4,
           'images':{x['image_relationship_id']:'q21.4/option/'+x['option_id']+'/0' for x in hints}},
          {'paragraph_id':'xml-p2','action':'replace','selectors':['q21.4/prompt/0'],'images':{}}]
validate_initial_choices(structure,bindings)
manifest=compile_native_manifest(raw,structure,bindings)
value=question();value.update(local_id='q21.4',kind='multiple_choice',options=[])
value['prompt'][0]['text']='离线合成公开测试；不是生产题目。'
with tempfile.TemporaryDirectory() as directory,patch.object(diagram_assets,'ASSET_DIR',Path(directory)):
    for letter in 'abc':
        block=diagram_assets.save_diagram({'kind':'scientific','family':'chemical_expression',
            'width':512,'height':128,'panel_count':1,'elements':[{'type':'text','panel':0,
                'x':20,'y':20,'size':20,'text':'PUBLIC '+letter}]})
        value['options'].append({'id':letter,'content':[block]})
    output=render_native_public(raw,structure,manifest,[value],asset_resolver=diagram_assets.load_native_diagram_png)
new,_=source_tree(output)
assert [dict(x.attrib) for x in p.xpath('.//*[local-name()="extent"]')]==[dict(x.attrib) for x in new.find('w:body/w:p',NS).xpath('.//*[local-name()="extent"]')]
assert new.xpath('//w:t/text()',namespaces=NS)[:3]==[h['source_prefix'] for h in hints]
assert source_path.read_bytes()==original
(root_path/'actual-p197-fresh-public-test.docx').write_bytes(output)
summary={'actual_source_sha256':hashlib.sha256(original).hexdigest(),'actual_paragraph_id':'xml-p197',
    'scope':'isolated actual source paragraph with synthetic public figures; not production question or PDF acceptance',
    'fixed_labels':manifest['entries'][0]['fixed_option_labels'],'option_ids':[o['id'] for o in value['options']],
    'fresh_trusted_png_count':3,'source_unchanged':True,'display_frames_unchanged':True,
    'model_calls':0,'database_writes':0,'output_sha256':hashlib.sha256(output).hexdigest()}
(root_path/'actual-p197-safe.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(summary,ensure_ascii=False))
