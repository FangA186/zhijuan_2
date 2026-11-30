"""Diagnose fallback-shaping boundaries without changing text or font metrics."""
from pathlib import Path
from copy import deepcopy
import re,json
from services.api.settings import settings
from services.reference_layout.native_linebox_probe import package,write_package
from services.reference_layout.native_model import NS,q
from services.template_documents.source_conversion import docx_to_pdf
from services.reference_layout.native_pdf_gate import validate_native_pdf
out=Path(__file__).parent
files,root=package((out/'math9-final-unvalidated.docx').read_bytes())
for run in list(root.findall('.//w:r',NS)):
 if any(c.tag not in {q('rPr'),q('t')} for c in run):continue
 ts=run.findall('w:t',NS)
 if len(ts)!=1 or '⊙' not in (ts[0].text or ''):continue
 text=ts[0].text;parent=run.getparent();pos=parent.index(run);parent.remove(run)
 for part in re.split('(⊙)',text):
  if not part:continue
  fresh=deepcopy(run);fresh.find('w:t',NS).text=part
  if part=='⊙':
   from lxml import etree as ET
   props=fresh.find('w:rPr',NS)
   if props is None:props=ET.Element(q('rPr'));fresh.insert(0,props)
   fonts=ET.SubElement(props,q('rFonts'))
   for key in ['ascii','hAnsi','eastAsia','cs']:fonts.set(q(key),'Arial')
  parent.insert(pos,fresh);pos+=1
raw=write_package(files,root);pdf=docx_to_pdf(raw)
(out/'math9-font-isolated.docx').write_bytes(raw);(out/'math9-font-isolated.pdf').write_bytes(pdf)
print(validate_native_pdf(raw,pdf,(out/'math9-source.pdf').read_bytes())['errors'])
