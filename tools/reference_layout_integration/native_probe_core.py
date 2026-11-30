"""Probe-only extraction of the native public renderer spine; no production hooks."""
import copy
import hashlib
import io
import tempfile
from pathlib import Path

from lxml import etree as ET
from pypdf import PdfReader

from services.reference_layout.native_model import NS, analyze, paragraphs, q, text
from services.reference_layout.native_package import sanitized,write_package
from services.reference_layout.native_text import clean_revision_markup,fill_paragraph,reject_unsafe_fields
from .native_probe_contract import bind_public


def keep_next(paragraph):
    properties=paragraph.find('w:pPr',NS)
    if properties is None:
        properties=ET.Element(q('pPr'))
        paragraph.insert(0,properties)
    existing=properties.find('w:keepNext',NS)
    if existing is None:
        existing=ET.SubElement(properties,q('keepNext'))
    existing.set(q('val'),'1')


def native_document(document,model,slots):
    body=document.find('w:body',NS)
    section=copy.deepcopy(body[model['boundary']-1].find('w:pPr/w:sectPr',NS))
    for child in list(body)[model['boundary']-1:]:
        body.remove(child)
    body.append(section)
    lookup={slot['id']:slot for slot in model['slots']}
    for index,block in enumerate(body):
        for identifier,paragraph in paragraphs(block,index):
            if identifier not in lookup:
                continue
            if lookup[identifier]['fixed_response_rule']:
                if '★' in text(paragraph):
                    fill_paragraph(paragraph,['□'])
            else:
                fill_paragraph(paragraph,slots[identifier])
    for height in document.xpath('//w:trHeight[@w:hRule="exact"]',namespaces=NS):
        height.set(q('hRule'),'atLeast')
    keep_next(body[45])
    keep_next(body[84])
    properties=body[85].find('w:tr/w:trPr',NS)
    if properties is None:
        properties=ET.Element(q('trPr'))
        body[85].find('w:tr',NS).insert(0,properties)
    if properties.find('w:cantSplit',NS) is None:
        ET.SubElement(properties,q('cantSplit'))
    for row in body[64].findall('w:tr',NS)[:2]:
        properties=row.find('w:trPr',NS)
        if properties is None:
            properties=ET.Element(q('trPr'))
            row.insert(0,properties)
        ET.SubElement(properties,q('tblHeader'),{q('val'):'1'})
    while len(body)>1 and body[-2].tag==q('p') and not text(body[-2]).strip():
        body.remove(body[-2])
    for index,node in enumerate(document.xpath('//*[local-name()="docPr" or local-name()="cNvPr"]')):
        node.set('name',f'public-probe-figure-{index+1}')
        node.set('descr','Synthetic public fixture image; not exam acceptance')
    clean_revision_markup(document)
    reject_unsafe_fields(document)
    if document.xpath('//w:altChunk|//w:object|//w:footnoteReference|//w:endnoteReference',namespaces=NS):
        raise ValueError('UNSUPPORTED_NATIVE_OBJECT')
    return document


def render_native_probe(source_docx,source_manifest,structure,bindings,public_projection,public_assets,
                        *,pdf_converter=None):
    """Same artifact tuple shape, always REVIEW; never mint job/lock/certificate."""
    if not isinstance(source_docx,bytes) or set(source_manifest)!={'filename','sha256'}:
        raise ValueError('SOURCE_MANIFEST_INVALID')
    if hashlib.sha256(source_docx).hexdigest()!=source_manifest['sha256']:
        raise ValueError('SOURCE_HASH_MISMATCH')
    if not source_manifest['filename'].lower().endswith('.docx'):
        raise ValueError('SOURCE_TYPE_UNSUPPORTED')
    with tempfile.TemporaryDirectory(prefix='native-integration-probe-') as directory:
        source=Path(directory)/'source.docx'
        source.write_bytes(source_docx)
        model,document=analyze(source)
        if structure!=model:
            raise ValueError('SOURCE_STRUCTURE_MISMATCH')
        slots,images=bind_public(model,bindings,public_projection,public_assets)
        document=native_document(document,model,slots)
        package,_=sanitized(source,document,images)
        target=Path(directory)/'public-probe.docx'
        write_package(package,target)
        docx=target.read_bytes()
    artifacts=[('student','接口夹具.docx','application/vnd.openxmlformats-officedocument.wordprocessingml.document',docx)]
    pages=0
    if pdf_converter is not None:
        pdf=pdf_converter(docx)
        pages=len(PdfReader(io.BytesIO(pdf)).pages)
        artifacts.append(('student','接口夹具.pdf','application/pdf',pdf))
    report={'status':'REVIEW','accepted':False,'page_count':pages,'overflow':[],
            'issues':[{'code':'PROBE_ONLY_SAMPLE_SPECIFIC','message':'Explicit fixture selectors; not admitted to production'}],
            'locked_version':None,'layout_hash':None,'source_sha256':model['source_sha256'],
            'public_fragments':sum(map(len,slots.values())),'public_assets':len(images),
            'pdf_execution':'NOT_EXECUTED' if pdf_converter is None else 'EXECUTED_NO_LAYOUT_ACCEPTANCE',
            'production_integration_verified':False,'model_generation_or_blind_solve_verified':False}
    return artifacts,report
