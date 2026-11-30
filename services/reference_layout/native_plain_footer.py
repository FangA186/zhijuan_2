"""Restore finite public page captions in the original footer runs and geometry."""
from copy import deepcopy
from io import BytesIO
import hashlib
import re
from zipfile import ZipFile,ZIP_DEFLATED
from lxml import etree as ET
from pypdf import PdfReader
import pypdfium2 as pdfium
from .native_model import NS,q,R

ALLOWED={'ftr','p','pPr','r','rPr','t','pStyle','jc','spacing','ind','tabs','tab',
    'rFonts','sz','szCs','b','bCs','color','lang','kern','noProof','snapToGrid','w',
    'contextualSpacing','keepNext','keepLines','position','textAlignment','rtl','bidi',
    'fldChar','instrText'}


def _plain(root):
    return all(node.tag.startswith('{'+NS['w']+'}') and ET.QName(node).localname in ALLOWED
        and not any(key.startswith('{'+R+'}') for key in node.attrib) for node in root.iter())


def _restore(root,title,subject):
    if not _plain(root):return None
    instructions=[(n.text or '').strip() for n in root.findall('.//w:instrText',NS)]
    text=''.join(root.xpath('.//w:t/text()',namespaces=NS))
    compact=''.join(text.split())
    pattern=re.compile(re.escape(subject)+r'试题卷第(\d{1,3})页共(\d{1,3})页')
    matches=list(pattern.finditer(compact)) if subject else []
    if not instructions and not root.findall('.//w:fldChar',NS) and 1<=len(matches)<=2 and ''.join(m[0] for m in matches)==compact:
        totals={int(m[2]) for m in matches}
        if len(totals)!=1 or any(not 1<=int(m[1])<=int(m[2]) for m in matches):
            raise ValueError('NATIVE_FOOTER_PAGE_LABEL_INVALID')
        return {'mode':'static_subject_pages','subject':subject,'pages':[int(m[1]) for m in matches],
                'total':totals.pop()}
    if instructions!=['PAGE'] or len(root.findall('w:p',NS))!=1:return None
    paragraph=root.find('w:p',NS)
    prefix=[];suffix=[];inside=False;seen=False
    for run in paragraph.findall('w:r',NS):
        field=run.find('w:fldChar',NS)
        if field is not None:
            kind=field.get(q('fldCharType'))
            if kind=='begin':
                if inside or seen:return None
                inside=True;seen=True
            elif kind=='end':inside=False
        for node in run.findall('w:t',NS):
            if inside:node.text=''
            elif seen:suffix.append(node)
            else:prefix.append(node)
    before=''.join(n.text or '' for n in prefix);after=''.join(n.text or '' for n in suffix)
    match=re.fullmatch(r'(.+?)([\s·•|｜]*第\s*)',before)
    if inside or not prefix or not match or after.strip()!='页':return None
    for node in prefix:node.text=''
    prefix[0].text=title+match[2]
    return {'mode':'public_title_page','title':title,'marker':''.join(match[2].split()),'suffix':'页'}


def restore_plain_public_footers(source,candidate,title,subject):
    if not isinstance(title,str) or not 1<=len(title)<=180 or any(ord(c)<32 for c in title):
        raise ValueError('NATIVE_FOOTER_PUBLIC_TITLE_INVALID')
    with ZipFile(BytesIO(candidate)) as z:files={n:z.read(n) for n in z.namelist()}
    report={'version':'native-plain-public-footer.v1','items':[]}
    with ZipFile(BytesIO(source)) as z:
        for part in z.namelist():
            if not re.fullmatch(r'word/footer\d+\.xml',part) or part not in files:continue
            root=ET.fromstring(z.read(part));candidate_root=deepcopy(root)
            proof=_restore(candidate_root,title,subject)
            if proof is None:continue
            for node in candidate_root.iter():
                for key in list(node.attrib):
                    if ET.QName(key).localname.startswith('rsid') or ET.QName(key).localname in {'paraId','textId'}:
                        del node.attrib[key]
            files[part]=ET.tostring(candidate_root,encoding='UTF-8',xml_declaration=True,standalone=True)
            report['items'].append({'part':part,'source_part_sha256':hashlib.sha256(z.read(part)).hexdigest(),
                'public_part_sha256':hashlib.sha256(files[part]).hexdigest(),**proof})
    report['status']='APPLIED' if report['items'] else 'NO_PLAIN_SOURCE_FOOTER'
    if not report['items']:return candidate,report
    output=BytesIO()
    with ZipFile(output,'w',ZIP_DEFLATED) as z:
        for name,data in files.items():z.writestr(name,data)
    return output.getvalue(),report


def _footer_lines(pdf):
    pages=[]
    with pdfium.PdfDocument(pdf) as document:
        for page in document:
            text=page.get_textpage();rows=[]
            try:
                for index in range(text.count_chars()):
                    value=text.get_text_range(index,1)
                    if not value.strip():continue
                    left,bottom,right,top=text.get_charbox(index)
                    if top>80 or right<=left or top<=bottom:continue
                    center=(bottom+top)/2
                    row=next((r for r in rows if abs(r['center']-center)<=3),None)
                    if row is None:row={'center':center,'characters':[]};rows.append(row)
                    row['characters'].append((left,index,value))
            finally:text.close()
            pages.append(''.join(''.join(c[2] for c in sorted(row['characters']))
                for row in sorted(rows,key=lambda r:-r['center'])))
    return pages


def verify_plain_footer_pdf(pdf,report):
    if not report.get('items'):return
    pages=_footer_lines(pdf)
    whole=''.join(pages)
    for item in report.get('items',[]):
        if item['mode']=='public_title_page':
            title=''.join(item['title'].split())
            if any(f'{title}{item["marker"]}{i}页' not in text for i,text in enumerate(pages,1)):
                raise ValueError('NATIVE_PUBLIC_FOOTER_TEXT_MISSING')
        else:
            total=item['total']
            if total not in {len(pages),2*len(pages)} or any(
                    f'{item["subject"]}试题卷第{i}页共{total}页' not in whole for i in range(1,total+1)):
                raise ValueError('NATIVE_PUBLIC_FOOTER_PAGINATION_MISSING')
