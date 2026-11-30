"""Bind PDF-optimized raster signatures to exact registered source PNG bytes."""
from io import BytesIO
from copy import deepcopy
from zipfile import ZipFile
from lxml import etree as ET
from PIL import Image
from docx import Document
from docx.shared import Emu
from pypdf import PdfReader
from services.template_documents.source_conversion import docx_to_pdf
from .native_model import NS


def optimized_image_signatures(normalized, manifest, pixel_hash):
    with ZipFile(BytesIO(normalized)) as package:
        root=ET.fromstring(package.read('word/document.xml'))
        rels={r.get('Id'):r.get('Target') for r in ET.fromstring(package.read('word/_rels/document.xml.rels'))}
        records=[]
        document=Document()
        for item in manifest['objects']:
            rid=item['relationship_id']; matches=root.xpath('//a:blip[@r:embed=$rid]',namespaces=NS,rid=rid)
            if len(matches)!=1: raise ValueError('NORMALIZATION_PDF_SIGNATURE_ANCHOR_AMBIGUOUS')
            parent=matches[0]
            while ET.QName(parent).localname not in {'inline','anchor'}: parent=parent.getparent()
            extent=next(node for node in parent if ET.QName(node).localname=='extent')
            cx,cy=int(extent.get('cx')),int(extent.get('cy'))
            raw=package.read('word/'+rels[rid])
            run=document.add_paragraph().add_run(); picture=run.add_picture(BytesIO(raw),width=Emu(cx),height=Emu(cy))
            inline=picture._inline
            source_crop=matches[0].getparent().find('{'+NS['a']+'}srcRect')
            if source_crop is not None:
                fill=inline.xpath('.//a:blip')[0].getparent()
                fill.insert(1,deepcopy(source_crop))
            for side in ('distT','distB','distL','distR'):inline.set(side,'0')
            records.append(item)
    stream=BytesIO();document.save(stream)
    pdf=PdfReader(BytesIO(docx_to_pdf(stream.getvalue())))
    ordered=[]
    for page in pdf.pages:
        def visitor(op,args,matrix,_text):
            if op==b'Do': ordered.append(pixel_hash(page.images[str(args[0])].image))
        page.extract_text(visitor_operand_before=visitor)
    if len(ordered)!=len(records):raise ValueError('NORMALIZATION_PDF_SIGNATURE_COUNT_CHANGED')
    result={}
    for key,item in zip(ordered,records):
        if key in result:raise ValueError('NORMALIZATION_PDF_SIGNATURE_NOT_UNIQUE')
        result[key]=[item]
    return result
