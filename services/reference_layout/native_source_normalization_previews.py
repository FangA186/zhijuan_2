"""Read inert original PDF equation-preview pixels with unique source SHA/frame binding."""
from io import BytesIO
import hashlib
import posixpath
from zipfile import ZipFile
from lxml import etree as ET
from pypdf import PdfReader
from .native_manifest import source_tree
from .native_model import NS, q
from .native_source_normalization_shapes import equation_preview

FO = 'urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0'
# DOCX dimensions and PDF image matrices are quantized to one Word twip.
TWIP_PT = 1 / 20


def original_equation_previews(source, source_pdf, frames):
    root, paragraphs=source_tree(source)
    with ZipFile(BytesIO(source)) as package:
        rels={r.get('Id'):r for r in ET.fromstring(package.read('word/_rels/document.xml.rels'))}
        def read(rid):
            relation=rels.get(rid)
            if relation is None or relation.get('TargetMode')=='External': raise ValueError('NORMALIZATION_PREVIEW_RELATION_INVALID')
            target=posixpath.normpath('word/'+relation.get('Target',''))
            if not target.startswith(('word/media/','word/embeddings/')):raise ValueError('NORMALIZATION_PREVIEW_PATH_INVALID')
            return package.read(target)
        sources=[]
        for identifier,paragraph in paragraphs.items():
            for obj in paragraph.findall('.//'+q('object')):
                rid,ole,extent=equation_preview(obj,drawing_id=1)
                payload_sha=hashlib.sha256(read(ole)).hexdigest()
                matched=[f for f in frames['frames'] if f['kind']=='object-ole' and f['payload_sha256']==payload_sha]
                if len(matched)!=1:raise ValueError('NORMALIZATION_ENGINE_FRAME_NOT_UNIQUE')
                frame=matched[0]
                for side in ('left','right','top','bottom'):
                    if frame['graphic_properties'].get('{%s}margin-%s'%(FO,side))!='0cm':
                        raise ValueError('NORMALIZATION_ENGINE_MARGIN_UNSUPPORTED')
                dimensions=[float(frame[k].removesuffix('cm'))*72/2.54 for k in ('width','height')]
                if any(abs(a-b/12700)>TWIP_PT for a,b in zip(dimensions,extent)):
                    raise ValueError('NORMALIZATION_ENGINE_SIZE_CHANGED')
                sources.append({'paragraph_id':identifier,'rid':rid,'preview_sha256':hashlib.sha256(read(rid)).hexdigest(),
                    'ole_sha256':payload_sha,'extent':extent,'frame':frame,'matches':[]})
    pdf=PdfReader(BytesIO(source_pdf))
    for page_number,page in enumerate(pdf.pages,1):
        def visitor(op,args,matrix,_text):
            if op!=b'Do':return
            a,b,c,d,e,f=map(float,matrix)
            if b or c or a<=0 or d<=0:return
            for item in sources:
                if all(abs(value-expected/12700)<=TWIP_PT+1e-8 for value,expected in zip((a,d),item['extent'])):
                    item['matches'].append((page_number,str(args[0]),[e,f,e+a,f+d],page.images[str(args[0])].image))
        page.extract_text(visitor_operand_before=visitor)
    pixels, provenance={},[]
    for item in sources:
        if len(item['matches'])!=1:raise ValueError('NORMALIZATION_SOURCE_PDF_FRAME_NOT_UNIQUE')
        page,name,rect,image=item['matches'][0]
        output=BytesIO();image.save(output,'PNG');raw=output.getvalue()
        if item['preview_sha256'] in pixels:raise ValueError('NORMALIZATION_PREVIEW_SOURCE_NOT_UNIQUE')
        pixels[item['preview_sha256']]=raw
        provenance.append({'paragraph_id':item['paragraph_id'],'relationship_id':item['rid'],
            'ole_sha256':item['ole_sha256'],'preview_sha256':item['preview_sha256'],
            'source_pdf_page':page,'source_pdf_rect_pt':rect,'source_pdf_image_sha256':hashlib.sha256(raw).hexdigest(),
            'source_pixel_size':list(image.size),'frame_binding':'OLE_SHA_FODT_UNIQUE_SIZE_PDF_UNIQUE'})
    return pixels,provenance
