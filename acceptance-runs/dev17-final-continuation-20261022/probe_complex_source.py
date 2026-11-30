"""Temporary private probe investigation; never return its documents to users."""
from pathlib import Path
from lxml import etree as ET
from services.api.settings import settings
from services.reference_layout.native_linebox_probe import package, write_package, REL, PREFIX
from services.reference_layout.native_model import NS,q
from services.template_documents.source_conversion import docx_to_pdf
from services.reference_layout.native_linebox_pdf import unchanged_probe
root=Path(__file__).resolve().parent
for stem,path in [('source',root/'private-student-source-baseline.docx'),('old',Path('acceptance-runs/dev17-chemistry-native-web-20261022/学生试卷.docx'))]:
 data=path.read_bytes();files,doc=package(data);rels=ET.fromstring(files['word/_rels/document.xml.rels']);pids=[]
 for i,p in enumerate(doc.findall('.//w:p',NS),1):
  if p.getparent().tag not in {q('body'),q('tc')}:continue
  runs=[r for r in p.findall('w:r',NS) if r.find('w:t',NS) is not None and ''.join(r.xpath('./w:t/text()',namespaces=NS)).strip()]
  if not runs:continue
  rid=f'zjComplexProbe{i}'
  ET.SubElement(rels,'{'+REL+'}Relationship',Id=rid,Type='http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink',Target=PREFIX+f'xml-p{i}',TargetMode='External')
  for run in runs:
   position=p.index(run);p.remove(run);link=ET.Element(q('hyperlink'),{'{'+NS['r']+'}id':rid});link.append(run);p.insert(position,link)
  pids.append(i)
 files['word/_rels/document.xml.rels']=ET.tostring(rels,encoding='UTF-8',xml_declaration=True,standalone=True)
 marked=write_package(files,doc);pdf=docx_to_pdf(marked);(root/f'private-{stem}-complex-probe.pdf').write_bytes(pdf)
 baseline=docx_to_pdf(data);unchanged_probe(baseline,pdf);print(stem,'unchanged PASS','eligible',len(pids))
