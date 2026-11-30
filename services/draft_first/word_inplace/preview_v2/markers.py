"""Split source paragraphs at expected question/heading markers."""
import re
from docx.oxml.ns import qn

from ..inventory import own_text
from ..numbering import chinese_number

NOTICE_HEAD_RE = re.compile(r'^\s*(?:注意事项|考生须知|答题须知|答题说明|考试说明|温馨提示|作答要求)\s*[：:。]?')
NOTICE_ITEM_RE = re.compile(r'^\s*(\d{1,2})\s*[．.、]')
PART_BANNER_RE = re.compile(r'^\s*第\s*[一二三四五六七八九十\d]+\s*部\s*分')


class PreviewLayoutError(ValueError):
    """The source template has no safe question region to edit."""


def _split_paragraph(paragraph, offset):
    """Split at a character offset, keeping run formatting on both sides."""
    if offset <= 0 or not own_text(paragraph)[:offset].strip():
        return paragraph
    nodes = [node for node in paragraph.iter(qn('w:t'))]
    position, hit = 0, None
    for node in nodes:
        length = len(node.text or '')
        if offset < position + length or (offset == position and length == 0):
            hit = (node, offset - position)
            break
        position += length
    if hit is None:
        return None
    target, cut = hit
    right = paragraph.makeelement(paragraph.tag, dict(paragraph.attrib))
    for child in paragraph:
        right.append(_empty_clone(child))
    right_text = [node for node in right.iter(qn('w:t'))]
    # The clone has the same node order; trim its leading text and the source tail.
    index = nodes.index(target)
    for position, node in enumerate(nodes):
        if position < index:
            node.text = ''
        elif position == index:
            node.text = (node.text or '')[:cut]
        else:
            node.text = ''
    for position, node in enumerate(right_text):
        if position < index:
            node.text = ''
        elif position == index:
            node.text = (node.text or '')[cut:]
    for shape in list(right.iter(qn('w:drawing'))) + list(right.iter(qn('w:pict'))):
        parent = shape.getparent()
        if parent is not None:
            parent.remove(shape)
    paragraph.addnext(right)
    return right


def _empty_clone(element):
    from copy import deepcopy
    return deepcopy(element)


def _question_marker(text, expected):
    import re
    pattern = re.compile(r'(?:^|[\s_＿。；;，,、）)])\s*(\d{1,2})\s*[．.、]')
    for match in pattern.finditer(text):
        if int(match.group(1)) == expected:
            return match.start(1)
    return None


def _heading_marker(text, expected):
    import re
    pattern = re.compile(r'(?:^|[\s_＿。；;，,、）)])([一二三四五六七八九十]+)、')
    for match in pattern.finditer(text):
        if chinese_number(match.group(1)) == expected:
            return match.start(1)
    return None


def _all_paragraphs(element):
    return list(element.iter(qn('w:p')))


def split_markers(body, question_total):
    """Split paragraphs so every expected question/heading starts its own paragraph."""
    expected_question, expected_heading = 1, 1
    question_starts, heading_starts = [], []
    in_notice, notice_num = False, 0
    children = [child for child in body if child.tag != qn('w:sectPr')]
    for child in children:
        if child.tag != qn('w:p'):
            continue
        raw_text = own_text(child)
        if not heading_starts and not question_starts:
            if NOTICE_HEAD_RE.match(raw_text):
                in_notice, notice_num = True, 0
                continue
            if in_notice:
                if _heading_marker(raw_text, expected_heading) is not None or PART_BANNER_RE.match(raw_text):
                    in_notice = False
                elif not raw_text.strip():
                    continue
                else:
                    item = NOTICE_ITEM_RE.match(raw_text)
                    if item and int(item.group(1)) == notice_num + 1:
                        notice_num += 1
                        continue
                    in_notice = False
        while True:
            current = child
            text = own_text(current)
            heading = (_heading_marker(text, expected_heading)
                       if expected_heading <= 99 else None)
            question = (_question_marker(text, expected_question)
                        if expected_question <= question_total else None)
            if heading is not None and (question is None or heading <= question):
                right = _split_paragraph(current, heading)
                if right is None:
                    break
                heading_starts.append(right)
                expected_heading += 1
                child = right
                continue
            if question is not None:
                right = _split_paragraph(current, question)
                if right is None:
                    break
                question_starts.append(right)
                expected_question += 1
                child = right
                continue
            break
    if expected_question <= question_total:
        if question_starts:
            return question_starts, heading_starts
        if heading_starts:
            return list(heading_starts), list(heading_starts)
        raise PreviewLayoutError(
            f'原模板只定位到 {expected_question - 1} 道题，当前初稿有 {question_total} 道，无法安全原位预览')
    return question_starts, heading_starts


