"""Paginate editable blocks at the source's half-page width before pairing them.

The probe carries tiny, disposable text markers. Only the original document
elements enter the deliverable. This also gives both halves their own caption.
"""
import re
from copy import deepcopy
from io import BytesIO
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from docx.text.paragraph import Paragraph
from pypdf import PdfReader
from .docx_helpers import as_bytes, pdf_from_docx
from .pdf_exam_stationery import FRAMES, _panels, finish_sheet


def _blocks(document):
    return [n for n in document.element.body if n.tag != qn('w:sectPr')]


def _probe(data):
    doc=Document(BytesIO(data))
    section=doc.sections[0]
    width=section.page_width.pt
    factor=width/1000
    left,top,right,bottom=FRAMES[0]
    gap=float(section._sectPr.xpath('./w:cols/@w:space')[0])/20
    section.page_width=Pt(((right-left)*factor-gap)/2+40)
    section.left_margin=section.right_margin=Pt(20)
    section.page_height=Pt((bottom-top)*factor+40-12)
    section.top_margin=section.bottom_margin=Pt(20)
    section._sectPr.xpath('./w:cols')[0].set(qn('w:num'),'1')
    section.footer.paragraphs[0].clear()
    for i,block in enumerate(_blocks(doc)):
        paragraphs=[block] if block.tag==qn('w:p') else block.xpath('.//w:p')
        first=Paragraph(paragraphs[0],doc)
        run=first.add_run(f'ZJP{i:04d}Z')
        run.font.size=Pt(2)
        if first.runs:
            first._p.insert(1 if first._p.pPr is not None else 0,run._r)
        for node in paragraphs:
            Paragraph(node,doc).paragraph_format.keep_together=True
    reader=PdfReader(BytesIO(pdf_from_docx(as_bytes(doc))))
    starts=[]
    for page in reader.pages:
        ids=re.findall(r'ZJP(\d{4})Z',page.extract_text())
        if not ids:
            raise ValueError('参考卷分页遇到跨整栏的内容块，请核对该题排版')
        starts.append(int(ids[0]))
    if not starts or starts[0]!=0 or starts!=sorted(set(starts)):
        raise ValueError('试卷逻辑页次序无法确认')
    return starts


def _break_before(target, section_break, properties):
    p=OxmlElement('w:p')
    target.addprevious(p)
    pr=OxmlElement('w:pPr')
    p.append(pr)
    spacing=OxmlElement('w:spacing')
    for key,value in [('line','20'),('lineRule','exact'),('before','0'),('after','0')]:
        spacing.set(qn('w:'+key),value)
    pr.append(spacing)
    if section_break:
        pr.append(deepcopy(properties))
    else:
        r=OxmlElement('w:r')
        br=OxmlElement('w:br')
        br.set(qn('w:type'),'column')
        r.append(br)
        p.append(r)


def paginate_exam(data,spec,title):
    from .pdf_exam_fonts import declare_exam_fonts
    data=declare_exam_fonts(data)
    starts=_probe(data)
    doc=Document(BytesIO(data))
    blocks=_blocks(doc)
    original=doc.sections[0]._sectPr
    for i,start in enumerate(starts[1:],1):
        _break_before(blocks[start], i%2==0, original)
    panels=_panels(spec)
    count=len(doc.sections)
    for i,section in enumerate(doc.sections):
        slot=i if i<4 else (2 if i%2==0 else 3)
        finish_sheet(section,i,count,title,panels[slot])
    result=as_bytes(doc)
    # Reject extra sheets/column overflow instead of shipping wrong logical numbers.
    proof=PdfReader(BytesIO(pdf_from_docx(result)))
    if len(proof.pages)!=count:
        raise ValueError('排入原卷后有内容超出逻辑页，请重新核对版式')
    for i,page in enumerate(proof.pages):
        text=''.join(page.extract_text().split())
        captions=re.findall(r'第(\d+)页共(\d+)页',text)
        expected=[(str(n),str(count*2)) for n in (2*i+1,2*i+2)]
        if captions!=expected:
            raise ValueError('试卷左右两栏的页码校验失败')
    return result
