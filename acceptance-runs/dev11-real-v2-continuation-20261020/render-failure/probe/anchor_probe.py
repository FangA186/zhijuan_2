"""Private offline experiment: zero-visible-text paragraph self links, safe metadata only."""
import json
import sys
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as ET
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
import services.api.settings
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.template_documents.repository import TemplateDocumentRepository
from services.workbench.native_template_workflow import native_source
from services.reference_layout.native_baseline import student_source_package
from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_model import NS, q
from services.template_documents.source_conversion import docx_to_pdf
from services.reference_layout.native_pdf_gate import inspect_pdf

HERE = Path(__file__).resolve().parent
MODE = sys.argv[1] if len(sys.argv) > 1 else 'anchor'
repo = PostgresJobRepository()
session = WorkbenchRepository(repo).get('90d500d0-2e7a-54d9-b98a-9e1150918887')
native = session['state']['native_template']
bundle = TemplateDocumentRepository(repo).get_source_bundle(session['state']['structure']['template_id'])
source = native_source(bundle)
_, original = source_tree(source)
excluded = {entry['paragraph_id'] for entry in native['manifest']['entries'] if entry['action'] == 'exclude'}
source_ids = [pid for pid in original if pid not in excluded]


def probe(data, ids):
    with ZipFile(BytesIO(data)) as package:
        files = {name: package.read(name) for name in package.namelist()}
    root = ET.fromstring(files['word/document.xml'])
    rels = ET.fromstring(files['word/_rels/document.xml.rels'])
    paragraphs = root.findall('.//w:p', NS)
    if len(paragraphs) != len(ids): raise ValueError('Paragraph count mismatch')
    for index, (pid, paragraph) in enumerate(zip(ids, paragraphs, strict=True), 1):
        if MODE == 'urn-body-runs':
            if paragraph.getparent().tag != q('body'): continue
            if any(child.tag not in {q('pPr'), q('r')} for child in paragraph): continue
            runs = paragraph.findall('w:r', NS)
            if not runs or any(any(child.tag not in {q('rPr'), q('t')} for child in run) for run in runs): continue
        children = [child for child in paragraph if child.tag != q('pPr')]
        if not children: continue
        anchor = 'native_' + pid.replace('-', '_')
        start = ET.Element(q('bookmarkStart'), {q('id'): str(index), q('name'): anchor})
        end = ET.Element(q('bookmarkEnd'), {q('id'): str(index)})
        link = ET.Element(q('hyperlink'), {q('anchor'): anchor, q('tooltip'): anchor})
        if MODE.startswith('urn'):
            link.attrib.pop(q('anchor'))
            link.set('{'+NS['r']+'}id', 'probeLink'+str(index))
            ET.SubElement(rels, '{http://schemas.openxmlformats.org/package/2006/relationships}Relationship',
                Id='probeLink'+str(index), Type='http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink',
                Target='urn:zhijuan-probe:'+pid, TargetMode='External')
        if MODE in {'urn-runs', 'urn-body-runs'}:
            for child in children:
                if child.tag != q('r'): continue
                position = paragraph.index(child)
                paragraph.remove(child)
                wrapper = ET.Element(q('hyperlink'), dict(link.attrib))
                wrapper.append(child)
                paragraph.insert(position, wrapper)
            paragraph.insert(1 if paragraph.find('w:pPr', NS) is not None else 0, start)
            paragraph.append(end)
        else:
            for child in children:
                paragraph.remove(child)
                link.append(child)
            paragraph.extend([start, link, end])
    files['word/_rels/document.xml.rels'] = ET.tostring(rels, encoding='UTF-8', xml_declaration=True, standalone=True)
    files['word/document.xml'] = ET.tostring(root, encoding='UTF-8', xml_declaration=True, standalone=True)
    result = BytesIO()
    with ZipFile(result, 'w', ZIP_DEFLATED) as package:
        for name, value in files.items(): package.writestr(name, value)
    return result.getvalue()


def annotation_metadata(pdf):
    reader = PdfReader(BytesIO(pdf)); annotations = []
    for page_index, page in enumerate(reader.pages):
        for item in page.get('/Annots', []):
            item = item.get_object()
            dest = item.get('/Dest')
            action = item.get('/A')
            if action: dest = action.get('/D', action.get('/URI', dest))
            if isinstance(dest, list):
                dest = [str(x) if not isinstance(x, (int, float, str)) else x for x in dest]
            annotations.append({'page': page_index + 1, 'keys': sorted(item.keys()),
                'rect': [float(v) for v in item.get('/Rect', [])],
                'dest': str(dest) if not isinstance(dest, list) else dest,
                'contents': str(item.get('/Contents', ''))[:80]})
    return {'named_destination_names': list(reader.named_destinations), 'annotations': annotations}

summary = {'scope': 'private probe; no production change or model call', 'paragraph_count': len(source_ids)}
for label, data in [('source', student_source_package(source, native['manifest'])),
                    ('actual', (HERE.parent / 'student.docx').read_bytes())]:
    pdf = docx_to_pdf(probe(data, source_ids))
    # Keep private PDFs local to the requested probe folder; report stores no source prose.
    (HERE / (label + '-'+MODE+'-probe.pdf')).write_bytes(pdf)
    baseline = (HERE.parent / ('source-student.pdf' if label == 'source' else 'student.pdf')).read_bytes()
    metadata = annotation_metadata(pdf)
    summary[label] = {'baseline_pages': inspect_pdf(baseline), 'probe_pages': inspect_pdf(pdf),
                      'annotation_count': len(metadata['annotations']),
                      'named_destination_count': len(metadata['named_destination_names'])}
    (HERE / (label + '-'+MODE+'-anchors.json')).write_text(json.dumps(metadata, ensure_ascii=False, indent=2))
(HERE / (MODE+'-summary.json')).write_text(json.dumps(summary, ensure_ascii=False, indent=2))
print(json.dumps(summary, ensure_ascii=False))
