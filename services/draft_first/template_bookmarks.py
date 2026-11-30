"""Restore only freshly generated public-node bookmarks after source sanitization."""
from lxml import etree as ET
from docx.oxml.ns import qn

from .docx_helpers import node_bookmark
from .word_integrity import node_label, preorder_node_ids

MARKER = '{urn:zhijuan:public-render-runtime}bookmark'


def _append_marker(paragraph, bookmark_name):
    existing = (paragraph.get(MARKER) or '').split()
    existing.append(bookmark_name)
    paragraph.set(MARKER, ' '.join(existing))


def _target_paragraph(element):
    cur = element
    while cur is not None and cur.tag != qn('w:p'):
        cur = cur.getparent()
    if cur is not None:
        return cur
    return element.find('.//' + qn('w:p')) if element is not None else None


def mark_node(paragraph, node_id):
    _append_marker(paragraph, node_bookmark(node_id))


def mark_generated(root, content):
    allowed = {node_bookmark(n['node_id']) for n in content['nodes']}
    for bookmark in root.iter(qn('w:bookmarkStart')):
        name = bookmark.get(qn('w:name'))
        if name not in allowed:
            continue
        target = _target_paragraph(bookmark.getparent())
        if target is not None:
            _append_marker(target, name)


def restore_public_bookmarks(package, content):
    root = ET.fromstring(package['word/document.xml'])
    nodes = content.get('nodes') or []
    by_id = {n['node_id']: n for n in nodes}
    allowed = {node_bookmark(n['node_id']): n for n in nodes}
    seen = set()
    for paragraph in root.iter(qn('w:p')):
        raw = paragraph.attrib.pop(MARKER, None)
        if not raw:
            continue
        insert_at = 1 if paragraph.find(qn('w:pPr')) is not None else 0
        for name in raw.split():
            if name not in allowed:
                raise ValueError('公开节点书签未知：' + name)
            if name in seen:
                raise ValueError('公开节点书签重复：' + node_label(allowed[name], by_id))
            seen.add(name)
            identifier = str(len(seen))
            start = ET.Element(qn('w:bookmarkStart'))
            start.set(qn('w:id'), identifier)
            start.set(qn('w:name'), name)
            end = ET.Element(qn('w:bookmarkEnd'))
            end.set(qn('w:id'), identifier)
            paragraph.insert(insert_at, start)
            insert_at += 1
            paragraph.append(end)
    if seen != set(allowed):
        missing = [node_label(by_id[nid], by_id) for nid in preorder_node_ids(content)
                   if node_bookmark(nid) not in seen]
        raise ValueError(f'公开节点未全部绑定到Word书签（缺少{len(missing)}个）：' + '、'.join(missing[:6]))
    # mc:Ignorable names prefixes in attribute text; retain the source root's
    # declarations even when lxml sees no QName use for those prefixes.
    ET.cleanup_namespaces(root, keep_ns_prefixes=[prefix for prefix in root.nsmap if prefix])
    package['word/document.xml'] = ET.tostring(root, encoding='UTF-8', xml_declaration=True, standalone=True)
    return package
