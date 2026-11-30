"""Local experimental source-flow padding only, never writes application state."""
from pathlib import Path
from copy import deepcopy
from lxml import etree as ET
from services.api.settings import settings
from services.reference_layout.native_linebox_probe import package,write_package
from services.reference_layout.native_model import NS,q
from services.template_documents.source_conversion import docx_to_pdf
r=Path(__file__).resolve().parent
_,src=package((r/'private-student-source-baseline.docx').read_bytes());files,actual=package(Path('acceptance-runs/dev17-chemistry-native-web-20261022/学生试卷.docx').read_bytes())
for p,t in zip(src.findall('.//w:p',NS),actual.findall('.//w:p',NS)):
 for tag in ['keepNext','pageBreakBefore']:
  old=t.find('w:pPr/w:'+tag,NS); wanted=p.find('w:pPr/w:'+tag,NS)
  if old is not None:old.getparent().remove(old)
  if wanted is not None:
   props=t.find('w:pPr',NS)
   if props is None:props=ET.Element(q('pPr'));t.insert(0,props)
   props.append(deepcopy(wanted))
data=write_package(files,actual);(r/'flow-restore-breaks.docx').write_bytes(data);(r/'flow-restore-breaks.pdf').write_bytes(docx_to_pdf(data));print('restored keepNext')
