"""Private local line-flow experiment; no model or database writes."""
from pathlib import Path
from copy import deepcopy
from collections import defaultdict
from io import BytesIO
from pypdf import PdfReader
from lxml import etree as ET
from services.api.settings import settings
from services.reference_layout.native_linebox_probe import package,write_package
from services.reference_layout.native_source_flow_probe import make_flow_probe,PREFIX,flow_anchors
from services.reference_layout.native_linebox_flow import document_columns
from services.reference_layout.native_linebox_pdf import unchanged_probe
from services.reference_layout.native_model import NS,q
from services.template_documents.source_conversion import docx_to_pdf
import json
r=Path(__file__).resolve().parent;source=(r/'private-raw-source.docx').read_bytes();candidate=(r/'first-completed-student.docx').read_bytes();_,src=package(source);files,doc=package(candidate);sources=src.findall('.//w:p',NS);paragraphs=doc.findall('.//w:p',NS);ids=[f'xml-p{i}' for i in range(1,len(sources)+1)]
for p,t in zip(sources,paragraphs):
 for tag in ['keepNext','pageBreakBefore']:
  old=t.find('w:pPr/w:'+tag,NS); wanted=p.find('w:pPr/w:'+tag,NS)
  if old is not None:old.getparent().remove(old)
  if wanted is not None:
   props=t.find('w:pPr',NS)
   if props is None:props=ET.Element(q('pPr'));t.insert(0,props)
   props.append(deepcopy(wanted))
candidate=write_package(files,doc)
def measured(data):
 marked,allowed=make_flow_probe(data,ids);a,b=docx_to_pdf(data),docx_to_pdf(marked);unchanged_probe(a,b);groups=defaultdict(list)
 for page_index,page in enumerate(PdfReader(BytesIO(b)).pages):
  for ref in page.get('/Annots',[]):
   item=ref.get_object();uri=(item.get('/A') or {}).get('/URI','')
   if uri.startswith(PREFIX):groups[uri[len(PREFIX):]].append((page_index,list(map(float,item['/Rect']))))
 result={}
 for pid,values in groups.items():
  lines=[]
  for page,rect in sorted(values,key=lambda x:(x[0],x[1][0]>550,-x[1][3])):
   if not any(page==p and int(rect[0]>550)==c and min(rect[3],top)-max(rect[1],bottom)>.5 for p,c,top,bottom in lines):lines.append((page,int(rect[0]>550),rect[3],rect[1]))
  result[pid]={'count':len(lines),'lines':lines}
 return result,b
before,_=measured(source);actual,_=measured(candidate);changes=[];overflow=[]
for pid,p in zip(ids,paragraphs):
 if pid not in before or pid not in actual:continue
 delta=before[pid]['count']-actual[pid]['count']
 if delta<0:overflow.append({'pid':pid,'source_lines':before[pid]['count'],'actual_lines':actual[pid]['count']});continue
 if delta==0:continue
 run=ET.Element(q('r'));props=p.find('w:r/w:rPr',NS)
 if props is not None:run.append(deepcopy(props))
 for _ in range(delta):ET.SubElement(run,q('br'))
 p.append(run);changes.append({'pid':pid,'blank_lines':delta})
candidate=write_package(files,doc);(r/'line-flow-trial.docx').write_bytes(candidate);pdf=docx_to_pdf(candidate);(r/'line-flow-trial.pdf').write_bytes(pdf);final,probe=measured(candidate)
report={'changes':changes,'overflow':overflow,'source':before,'actual':final};(r/'line-flow-trial.json').write_text(json.dumps(report,indent=2));print('changes',changes,'overflow',overflow)
print('same first line flow',sum(a['lines'][0][:2]==final[k]['lines'][0][:2] for k,a in before.items() if k in final),'total',len(final))
print('wrong',[(k,a['lines'][0][:2],final[k]['lines'][0][:2]) for k,a in before.items() if k in final and a['lines'][0][:2]!=final[k]['lines'][0][:2]])
