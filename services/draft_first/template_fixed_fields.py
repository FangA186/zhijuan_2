"""Preserve verified blank form labels and their original run layout."""
from copy import deepcopy
import re
from docx.oxml.ns import qn

_GRADE_HEADING = re.compile(
    r'(?:(?:[一二三四五六七八九十0-9]+年级)|(?:[初高][一二三]))'
    r'(?:\s*[上下]册)?\s*(?:语文|数学|英语|物理|化学|生物|科学|地理|历史|道德与法治|政治)?')


def grade_heading(block, spec):
    from .template_header_metadata import grade_subject
    from .word_inplace.inventory import own_text
    grade, subject = grade_subject(spec)
    text = own_text(block).strip()
    if grade and _GRADE_HEADING.fullmatch(text):
        return grade + subject
    return None


def restore_fixed_runs(original, clone):
    from .template_identity import blank_identity_text
    text = ''.join(t.text or '' for t in original.iter(qn('w:t')))
    if blank_identity_text(original) is None and ''.join(text.split()) != '密封线内不得答题':
        return False
    if original.xpath('.//w:fldChar|.//w:instrText|.//w:drawing|.//w:pict'):
        return False
    before, after = list(original.iter(qn('w:t'))), list(clone.iter(qn('w:t')))
    if len(before) != len(after):
        raise ValueError('固定信息栏结构发生变化')
    for source, target in zip(before, after, strict=True):
        target.text = source.text
    return True


def grade_frame(block):
    if block.tag != qn('w:p') or block.xpath('.//w:fldChar|.//w:instrText|.//w:drawing|.//w:pict'):
        return None
    text = ''.join(t.text or '' for t in block.iter(qn('w:t')))
    if not re.fullmatch(r'\s*等级\s*[:：]\s*[_＿﹍﹎—─…·.\s]+', text):
        return None
    result = deepcopy(block)
    for node in list(result.iter()):
        if node.tag in {qn('w:bookmarkStart'), qn('w:bookmarkEnd')}:
            node.getparent().remove(node)
    return result
