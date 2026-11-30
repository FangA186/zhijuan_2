"""Test grouping adjacent probe hyperlinks without changing source text/styles."""
import json
from lxml import etree as ET
from pathlib import Path
from services.api.settings import settings
from services.reference_layout.native_linebox_probe import package,write_package
from services.reference_layout.native_model import NS,q
from services.reference_layout.native_linebox_pdf import unchanged_probe
from services.template_documents.source_conversion import docx_to_pdf
out=Path(__file__).parent
files,root=package((out/'math9-probe.docx').read_bytes())
count=0
for p in root.findall('.//w:p',NS):
 previous=None
 for node in list(p):
  if node.tag!=q('hyperlink'):previous=None;continue
  if previous is not None and previous.attrib==node.attrib and all(ET.tostring(r.find('w:rPr',NS))==ET.tostring(node[0].find('w:rPr',NS)) for r in previous):
   previous.extend(list(node));p.remove(node);count+=1
  else:previous=node
raw=write_package(files,root);(out/'math9-probe-merged.docx').write_bytes(raw)
pdf=docx_to_pdf(raw);(out/'math9-probe-merged.pdf').write_bytes(pdf)
unchanged_probe((out/'math9-source.pdf').read_bytes(),pdf)
print('PASS: exact text/ink/image identity; merged',count)
