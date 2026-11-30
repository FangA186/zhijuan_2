"""Safety gate for kept template text: same allowlist as the v1 in-place renderer."""
import re

from docx.oxml.ns import qn

from ..errors import InplaceUnsupported
from ..inventory import own_text
from ..safety import ANSWER, audit_header_footer, classify_frame

HEADER_FILL = re.compile(r'年级|班级|姓名|学号|考号|准考证号|座位号|科目|试卷|考试|时量|时间|分钟|满分|分值|总分|计分|得分|成绩|学校')
HEADER_TBL_HINT = re.compile(r'题号|得分|总分|评卷|核分|作业内容|考查内容|单元|班级|姓名|学号|学校|满分|分值')


def blank_shell_span(children):
    """Return (first, frame_position) when template has only header/seal/blank/frame blocks."""
    frame_pos = len(children)
    while frame_pos > 0 and children[frame_pos - 1].tag == qn('w:tbl'):
        tbl = children[frame_pos - 1]
        text = ''.join(own_text(p) for p in tbl.iter(qn('w:p'))).strip()
        if not text or len(list(tbl.iter(qn('w:gridCol')))) >= 8:
            frame_pos -= 1
            continue
        break
    prefix = children[:frame_pos]
    while prefix and prefix[-1].tag == qn('w:p') and not own_text(prefix[-1]).strip():
        prefix = prefix[:-1]
    if not prefix:
        return None
    title_seen = False
    for el in prefix:
        text = ''.join(own_text(p) for p in el.iter(qn('w:p'))).strip()
        if ANSWER.search(text):
            return None
        if el.tag == qn('w:tbl'):
            if text and not HEADER_TBL_HINT.search(text):
                return None
            continue
        if el.tag == qn('w:p') and text and not HEADER_FILL.search(text):
            if title_seen or len(text) < 4:
                return None
            title_seen = True
    return len(prefix), frame_pos


def assert_frame_safe(source, layout):
    """Reject answer leaks and unknown kept text before any current content is written."""
    title_seen = False
    for element in layout['header']:
        tags = {node.tag.rsplit('}', 1)[-1] for node in element.iter()}
        if tags & {'vanish', 'webHidden', 'ins', 'del', 'moveFrom', 'moveTo'}:
            raise InplaceUnsupported([{'block_id': 'header', 'reason': '卷头含隐藏文字或修订标记'}])
        text = ''.join(own_text(paragraph) for paragraph in element.iter(qn('w:p')))
        if ANSWER.search(text):
            raise InplaceUnsupported([{'block_id': 'header', 'reason': '卷头含旧答案文字'}])
        if element.tag == qn('w:p') and text.strip() and not HEADER_FILL.search(text):
            if title_seen or len(text.strip()) < 4:
                raise InplaceUnsupported([{'block_id': 'header',
                                           'reason': '卷头含无法归属的可见文字：' + text.strip()[:12]}])
            title_seen = True
    blocks = layout['index']['blocks']
    frame_count = len(layout['frame'])
    frame_blocks = blocks[len(blocks) - frame_count:] if frame_count else []
    block_ids = []
    for block in frame_blocks:
        lines = [line.strip() for line in block.get('texts') or [] if line.strip()]
        if lines and all(re.fullmatch(r'[\d\s\t_＿\-—]*', line) for line in lines):
            continue
        block_ids.append(block['block_id'])
    classify_frame(layout['index'], block_ids)
    audit_header_footer(source, layout['index'], '')
