"""Private local experiment; no application or model writes."""
from pathlib import Path
from lxml import etree as ET
from services.api.settings import settings
from services.reference_layout.native_linebox_probe import package,write_package
from services.reference_layout.native_source_flow_probe import make_flow_probe,flow_anchors
from services.reference_layout.native_linebox_flow import document_columns
from services.reference_layout.native_linebox_pdf import unchanged_probe
from services.reference_layout.native_model import NS,q
from services.template_documents.source_conversion import docx_to_pdf
import json
r=Path(__file__).resolve().parent;source=(r/'private-student-source-baseline.docx').read_bytes();candidate=(r/'flow-restore-breaks.docx').read_bytes();_,src=package(source);ids=[f'xml-p{i}' for i in range(1,len(src.findall('.//w:p',NS))+1)];files,doc=package(candidate);columns=document_columns(files,doc)
def measured(data):
 marked,allowed=make_flow_probe(data,ids);a,b=docx_to_pdf(data),docx_to_pdf(marked);unchanged_probe(a,b);return flow_anchors(b,allowed,columns)
before=measured(source)
for round_index in range(3):
 actual=measured(candidate);paragraphs=doc.findall('.//w:p',NS);changes=[]
 available=[(pid,p) for pid,p in zip(ids,paragraphs) if pid in before and pid in actual]
 for (pid,p),(next_id,nxt) in zip(available,available[1:]):
  if p.getparent().tag!=q('body'):continue
  a,b,c,d=before[pid],before[next_id],actual[pid],actual[next_id]
  if (a['page'],a['column'])!=(b['page'],b['column']) or (c['page'],c['column'])!=(d['page'],d['column']):continue
  delta=(a['top']-b['top'])-(c['top']-d['top'])
  if delta<.8:continue
  props=p.find('w:pPr',NS)
  if props is None:props=ET.Element(q('pPr'));p.insert(0,props)
  spacing=props.find('w:spacing',NS)
  if spacing is None:spacing=ET.SubElement(props,q('spacing'))
  spacing.set(q('after'),str(int(spacing.get(q('after'),'0'))+round(delta*20)))
  changes.append({'pid':pid,'next':next_id,'after_delta':round(delta,2)})
 candidate=write_package(files,doc);(r/f'gap-trial-{round_index}.docx').write_bytes(candidate);(r/f'gap-trial-{round_index}.pdf').write_bytes(docx_to_pdf(candidate));print(round_index,len(changes),json.dumps(changes),flush=True)
result=measured(candidate)
print('anchors same-flow',sum((v['page'],v['column'])==(result[k]['page'],result[k]['column']) for k,v in before.items() if k in result),'total',len(result))
print('wrong',[(k,[v['page'],v['column']],[result[k]['page'],result[k]['column']]) for k,v in before.items() if k in result and (v['page'],v['column'])!=(result[k]['page'],result[k]['column'])])
(r/'source-gap-trial-measurements.json').write_text(json.dumps({'source':before,'actual':result},indent=2))
