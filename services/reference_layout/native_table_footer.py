"""Retain proven page-caption tables using only fresh finite public footer text."""
import re
from lxml import etree as ET
from .native_model import NS,q,R

SUBJECTS='数学|语文|英语|地理|历史|物理|化学|生物|道德与法治'
CAPTION=re.compile(r'(?:(?:初[一二三]|高[一二三]|[一二三四五六七八九]年级))?('+SUBJECTS+r')试(?:题)?卷第(\d{1,3})页[（(]共(\d{1,3})页[）)]')
ALLOWED={'ftr','p','pPr','r','rPr','t','pStyle','jc','spacing','ind','tabs','tab',
    'rFonts','sz','szCs','b','bCs','color','lang','kern','noProof','snapToGrid',
    'contextualSpacing','keepNext','keepLines','position','textAlignment','rtl','bidi',
    'widowControl','tbl','tblPr','tblW','tblLayout','tblLook','tblGrid','gridCol',
    'tr','trPr','trHeight','tc','tcPr','tcW','tcMar','top','start','end','bottom'}


def rebuild_public_table_footer(root):
    if root.tag!=q('ftr') or len(root.findall('w:tbl',NS))!=1:return False
    table=root.find('w:tbl',NS)
    if len(table.findall('w:tr',NS))!=1 or not 2<=len(table.findall('w:tr/w:tc',NS))<=4:return False
    if any(not n.tag.startswith('{'+NS['w']+'}') or ET.QName(n).localname not in ALLOWED
        or any(k.startswith('{'+R+'}') for k in n.attrib) for n in root.iter()):return False
    captions=[]
    for p in root.findall('.//w:p',NS):
        nodes=p.findall('.//w:t',NS);text=''.join(''.join(n.text or '' for n in nodes).split())
        if not text:continue
        match=CAPTION.fullmatch(text)
        if not match or p.getparent().tag!=q('tc'):return False
        subject,page,total=match[1],int(match[2]),int(match[3])
        if not 1<=page<=total<=200:return False
        captions.append((nodes,subject,page,total))
    if len(captions)!=2:return False
    if len({(s,t) for _,s,_,t in captions})!=1 or captions[1][2]!=captions[0][2]+1:return False
    if captions[0][2]%2!=1:return False
    for nodes,subject,page,total in captions:
        for node in nodes:node.text=''
        nodes[0].text=f'{subject}试卷第 {page} 页（共 {total} 页）'
    return True
