"""Direct Word bookmarks for multiple public nodes sharing one rendered paragraph."""
from hashlib import sha1
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from .docx_helpers import node_bookmark
from .word_integrity import node_label, preorder_node_ids


def add_bookmark(paragraph, node_id):
    identifier = str(int(sha1(node_id.encode()).hexdigest()[:8], 16) % 2000000000)
    start = OxmlElement('w:bookmarkStart')
    start.set(qn('w:id'), identifier)
    start.set(qn('w:name'), node_bookmark(node_id))
    end = OxmlElement('w:bookmarkEnd')
    end.set(qn('w:id'), identifier)
    paragraph.append(start)
    paragraph.append(end)


def assert_node_coverage(document, content):
    actual = document.element.xpath('//w:bookmarkStart/@w:name')
    nodes = content.get('nodes') or []
    by_id = {n['node_id']: n for n in nodes}
    expected = {node_bookmark(n['node_id']): n for n in nodes}
    seen, duplicates, unknown = set(), [], []
    for mark in actual:
        if mark not in expected:
            unknown.append(mark)
        elif mark in seen:
            duplicates.append(node_label(expected[mark], by_id))
        else:
            seen.add(mark)
    if unknown or duplicates or seen != set(expected):
        missing = [node_label(by_id[nid], by_id) for nid in preorder_node_ids(content)
                   if node_bookmark(nid) not in seen]
        detail = '；'.join(part for part in (
            f'缺少({len(missing)}): ' + '、'.join(missing[:6]) if missing else '',
            '重复: ' + '、'.join(duplicates[:6]) if duplicates else '',
            '未知: ' + ','.join(unknown[:6]) if unknown else '',
        ) if part)
        raise ValueError(f'学生Word节点书签不完整或重复，不能作为可编辑初稿导出（{detail}）')
