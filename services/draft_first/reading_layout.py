"""Printed passage labels for English reading groups in standard drafts."""
from docx.enum.text import WD_ALIGN_PARAGRAPH
from .docx_helpers import children


def add_reading_label(document, content, node):
    if not getattr(document, '_draft_english', False) or node['kind']!='shared_material':
        return
    by_id={n['node_id']:n for n in content['nodes']}
    root=node
    while root.get('parent_id'):
        root=by_id[root['parent_id']]
    if '阅读' not in root['text']:
        return
    siblings=[n for n in children(content,node['parent_id']) if n['kind']=='shared_material'
              and any(c['kind']=='question' and c['text'].strip() for c in children(content,n['node_id']))]
    if node not in siblings or len(siblings)<2:
        return
    paragraph=document.add_paragraph()
    paragraph.alignment=WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.keep_with_next=True
    paragraph.add_run(chr(ord('A')+siblings.index(node))).bold=True
