"""Allow only blank student-identity labels from source header paragraphs."""
import re
from docx.oxml.ns import qn

_LABEL = r'(?:学校|班级|姓名|考号|学号|准考证号|年级|座位号|座号)'
_BLANK = r'[_＿﹍﹎—─…·.\s]'
_SLOT = _LABEL + rf'\s*(?:[:：]{_BLANK}*|{_BLANK}+)'


def blank_identity_text(paragraph):
    # Copy no arbitrary source prose, filled personal data, fields or answers.
    text = ''.join(node.text or '' for node in paragraph.iter(qn('w:t')))
    if not re.fullmatch(r'\s*(?:' + _SLOT + r')+', text):
        return None
    if paragraph.xpath('.//w:fldChar|.//w:instrText|.//w:drawing|.//w:pict|.//w:vanish|.//w:webHidden'):
        return None
    return text
