"""Experiment: one paragraph hyperlink retains original run boundaries including spaces."""
from pathlib import Path
from lxml import etree as ET
from services.api.settings import settings
from services.reference_layout.native_linebox_probe import package,write_package,REL
from services.reference_layout.native_model import NS,q
from services.reference_layout.native_linebox_pdf import unchanged_probe
from services.template_documents.source_conversion import docx_to_pdf
out=Path(__file__).parent
files,root=package((out/'math9-probe.docx').read_bytes())
for paragraph in root.findall('.//w:p',NS):
 children=[x for x in paragraph if x.tag!=q('pPr')]
 if not children or any(x.tag not in {q('r'),q('hyperlink')} for x in children):continue
 links=[x for x in children if x.tag==q('hyperlink')]
 if not links:continue
 if len({x.get('{'+NS['r']+'}id') for x in links})!=1:continue
 link=ET.Element(q('hyperlink'),dict(links[0].attrib))
 for node in children:
  paragraph.remove(node)
  if node.tag==q('hyperlink'):link.extend(list(node))
  else:link.append(node)
 paragraph.append(link)
pdf=docx_to_pdf(write_package(files,root));(out/'math9-probe-full.pdf').write_bytes(pdf)
unchanged_probe((out/'math9-source.pdf').read_bytes(),pdf)
print('PASS exact text/ink/images')
