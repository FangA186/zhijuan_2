"""Read-only live inspection plus local renderer/bridge reproductions; no model calls."""
from pathlib import Path
from io import BytesIO
import copy,json,hashlib,sys
from zipfile import ZipFile
from docx import Document
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from tools.local_runtime import load_dotenv
from services.template_documents.source_conversion import legacy_to_docx,docx_to_pdf
from services.draft_first.layout_profile import extract_layout_profile,build_layout_preferences
from services.draft_first.render_student import student_docx
from services.draft_first.native_bridge import draft_content_to_native
from services.draft_first.input import _reference_docx
load_dotenv()
r=Path(__file__).resolve().parent
p=json.loads((r/'live-paper.json').read_text())
p['scoring'].pop('calculation',None)
source=Path('shijuan/高新一小五年级语文试卷(1).doc').read_bytes()
raw=legacy_to_docx(source,extension='.doc');(r/'reference.docx').write_bytes(raw)
refs={'template_id':'review-only','original_sha256':hashlib.sha256(source).hexdigest()}
profile=extract_layout_profile(raw,refs)
spec=copy.deepcopy(p['spec']);spec['layout_preferences']=build_layout_preferences({'template_id':'review-only'},docx_bytes=raw,source_refs=refs)
out=student_docx(p['content'],spec,p['scoring'],{},None,confirmed=True)
(r/'current-renderer-with-profile.docx').write_bytes(out)
(r/'current-renderer-with-profile.pdf').write_bytes(docx_to_pdf(out))
source_doc=Document(BytesIO(raw));out_doc=Document(BytesIO(out))
q,unknowns=draft_content_to_native(p['content'],p['scoring'])
flat=[]
def walk(items):
 for a in items:flat.append(a);walk(a['children'])
walk(q)
serialized=json.dumps(q,ensure_ascii=False)
materials=[n for n in p['content']['nodes'] if n['kind']=='paragraph' and n['parent_id'] in {x['node_id'] for x in p['content']['nodes'] if x['kind']=='shared_material'}]
q20=next(x for x in flat if x['local_id']=='q20')
space=next(n for n in p['content']['nodes'] if n['node_id']=='q20_as')
missing=build_layout_preferences({'template_id':'reference-but-unreadable'})
structure=json.loads(Path('acceptance-runs/real-paper-browser-20261101/reference-structure.json').read_text())
actual_bytes,actual_refs=_reference_docx(structure)
# Report source and output structure; do not mutate the current session.
def count_boxes(b):
 from lxml import etree
 with ZipFile(BytesIO(b)) as z:root=etree.fromstring(z.read('word/document.xml'))
 return len(root.xpath('//*[local-name()="txbxContent"]'))
result={'source_tables':len(source_doc.tables),'output_tables':len(out_doc.tables),'source_textboxes':count_boxes(raw),'output_textboxes':count_boxes(out),'profile_status':profile['status'],'profile_sections':profile['sections'],'output_size_mm':[round(out_doc.sections[0].page_width.mm,2),round(out_doc.sections[0].page_height.mm,2)],'output_columns':out_doc.sections[0]._sectPr.xpath('./w:cols/@w:num'),'shared_material_paragraph_count':len(materials),'shared_material_paragraphs_preserved_in_bridge':sum(n['text'] in serialized for n in materials),'q20_original_answer_lines':sum(x.startswith('___') for x in space['text'].splitlines()),'q20_bridge_answer_lines':q20['answer_space_lines'],'bridge_unknowns':unknowns,'unreadable_reference_preferences':missing,'live_reference_docx_readable':actual_bytes is not None,'live_reference_source_refs':actual_refs}
(r/'reproduction.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False,indent=2))
