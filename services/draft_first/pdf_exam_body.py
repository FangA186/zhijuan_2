"""Typeset new nodes for a reviewed paper whose writing spaces belong to the answer sheet."""
import re
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt
from docx.oxml.ns import qn
from .docx_helpers import add_image, children, roots
from .node_bookmarks import add_bookmark
from .template_geometry import column_width_twips


def _text(p, value, *, face='ShuS-SC', size=10.5, bold=False):
    run = p.add_run(value)
    run.bold = bold
    run.font.size = Pt(size)
    run._r.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),face)
    return run


def _paragraph(doc, node, value, *, indent=0, bold=False):
    p=doc.add_paragraph()
    add_bookmark(p._p,node['node_id'])
    p.paragraph_format.first_line_indent=Pt(indent)
    _text(p,value,bold=bold)
    return p


def _material(doc,node):
    lines=[s.strip() for s in node['text'].splitlines() if s.strip()]
    poem=len(lines)>4 and all(len(s)<32 for s in lines)
    for i,s in enumerate(lines or ['']):
        p=doc.add_paragraph()
        if i==0:
            add_bookmark(p._p,node['node_id'])
        if poem:
            p.paragraph_format.keep_with_next = i<len(lines)-1
        label=re.match(r'^(【[甲乙丙丁]】)(.+)$',s)
        if label:
            p.alignment=WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next=True
            _text(p,label[1])
            p=doc.add_paragraph()
            s=label[2]
        title=i==0 and len(lines)>1 and len(s)<=16 and not s.endswith(('。','：'))
        if poem or title:
            p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        elif s.startswith('（选自'):
            p.alignment=WD_ALIGN_PARAGRAPH.RIGHT
        else:
            p.paragraph_format.first_line_indent=Pt(21)
        _text(p,s,face='HYKaiTiJ',bold=title)


def _option(doc,node,labels,p=None):
    label=node.get('number_label') or ''
    text=node['text']
    if label and not text.startswith(label+'.'):
        text=label+'. '+text
    if p is None:
        p=doc.add_paragraph()
    add_bookmark(p._p,node['node_id'])
    p.paragraph_format.left_indent=Pt(10)
    _text(p,text+labels.get(node['node_id'],''),size=10.5)
    return p


def _blank(space):
    return not re.sub(r'作答区|题目|[\s0-9（）()：:_＿─—□]', '', space['text'])


def _fill_table(doc,content,subs,labels):
    table=doc.add_table(rows=0,cols=2)
    table.style='Table Grid'
    table.autofit=False
    width=column_width_twips(doc)/20
    table.columns[0].width=Pt(47)
    table.columns[1].width=Pt(width-47)
    for sub in subs:
        left,right=table.add_row().cells
        left.width,right.width=Pt(47),Pt(width-47)
        a,b=left.paragraphs[0],right.paragraphs[0]
        a.alignment=WD_ALIGN_PARAGRAPH.CENTER
        _text(a,sub.get('number_label') or '')
        add_bookmark(b._p,sub['node_id'])
        _text(b,sub['text']+labels.get(sub['node_id'],''))
        for space in children(content,sub['node_id']):
            add_bookmark(b._p,space['node_id'])


def render_exam_nodes(doc,content,labels,assets,store):
    on_paper = getattr(doc, '_draft_on_paper', False)

    def render(node):
        subs=children(content,node['node_id'])
        kind=node['kind']
        num=node.get('number_label') or ''
        text=node['text']
        if kind=='section':
            first,*more=text.splitlines()
            p=_paragraph(doc,node,(num+'、' if num else '')+first)
            p.paragraph_format.space_before=Pt(5)
            p.paragraph_format.keep_with_next=True
            for line in more:
                _text(doc.add_paragraph(),line)
        elif kind=='shared_material':
            _material(doc,node)
        elif kind=='image':
            add_image(doc,node,assets,store)
        elif kind=='question' and '\n邀请函\n' in text:
            intro,letter=text.split('\n邀请函\n',1)
            _paragraph(doc,node,num+'. '+intro+labels.get(node['node_id'],''))
            table=doc.add_table(rows=1,cols=1)
            table.style='Table Grid'
            table.autofit=False
            cell=table.cell(0,0)
            cell.width=table.columns[0].width=Pt(column_width_twips(doc)/20)
            p=cell.paragraphs[0]
            p.alignment=WD_ALIGN_PARAGRAPH.CENTER
            _text(p,'邀请函',size=12)
            for line in letter.splitlines():
                p=cell.add_paragraph()
                if re.match(r'^\d{4}年',line) or line.endswith('文学社'):
                    p.alignment=WD_ALIGN_PARAGRAPH.RIGHT
                _text(p,line,face='HYKaiTiJ')
        elif kind=='option':
            _option(doc,node,labels)
        elif kind == 'answer_space' and on_paper:
            from .template_answer_space import render_response_rules
            render_response_rules(doc, node)
        else:
            prefix=(num+'. ' if kind=='question' and num else num+' ' if num else '')
            p=_paragraph(doc,node,prefix+text+labels.get(node['node_id'],''))
            if kind in {'question','subquestion'}:
                p.paragraph_format.space_before=Pt(2)
        if not on_paper and kind=='question' and '默写' in text and len(subs)>=2 and all(
                sub['kind']=='subquestion' and '_' in sub['text'] and
                all(c['kind']=='answer_space' and _blank(c) for c in children(content,sub['node_id'])) for sub in subs):
            _fill_table(doc,content,subs,labels)
            return
        options=[s for s in subs if s['kind']=='option']
        # Use two pairs when they fit, otherwise put full-length sentences on separate lines.
        inline=len(options)==4 and all(len(s['text'])<=32 for s in options)
        for sub in subs:
            if not on_paper and sub['kind']=='answer_space' and _blank(sub):
                # Keep the anchor at the prompt. All original writing rows render in the companion sheet.
                add_bookmark(doc.paragraphs[-1]._p,sub['node_id'])
            elif inline and sub['kind']=='option':
                if options.index(sub)%2==0:
                    option_line=doc.add_paragraph()
                    option_line.paragraph_format.tab_stops.add_tab_stop(Pt(column_width_twips(doc)/40))
                else:
                    option_line.add_run('\t')
                _option(doc,sub,labels,option_line)
            else:
                render(sub)
    for root in roots(content):
        render(root)
