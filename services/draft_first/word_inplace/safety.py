"""Named allowlist for frame content kept outside replaced question ranges."""
import re
from io import BytesIO
from zipfile import ZipFile
from lxml import etree as ET
from .errors import InplaceUnsupported
from .inventory import qn, block_lookup, own_text

ANSWER = re.compile(r'参考答案|答案与解析|答案及解析|评分标准|评分细则|评分参考|(?:^|\n)\s*解析\s*[：:]')
LABELS = ('姓名', '班级', '学号', '考号', '准考证号', '座位号', '得分', '评卷人', '总分',
          '装订线', '密封线')
LABEL_TOKEN = re.compile(r'(?:%s)\s*[：:]?' % '|'.join(LABELS))
RULE = re.compile(r'^[\s_＿─—\-]+$')
# Only exact public exam instructions: no arbitrary filler can sit between prefix/target.
INSTRUCTION = re.compile(
    r'^(?:请将答案|请把答案|答案请)'
    r'(?:填涂在|填写在|写在|填在|涂在)'
    r'(?:答题卡|答题纸)'
    r'(?:上)?[。！!]?$')
HIDDEN = {'vanish', 'webHidden', 'specVanish'}
REVISION = {'ins', 'del', 'moveFrom', 'moveTo', 'delText'}
OBJECT = {'object', 'OLEObject', 'drawing', 'blip', 'imagedata', 'txbxContent', 'altChunk'}


def _tags(element):
    return {node.tag.rsplit('}', 1)[-1] for node in element.iter()}


def _block_texts(index, block_id):
    element = index['elements']['blocks'][block_id]
    if element.tag == qn('p'):
        return [own_text(element)]
    return [own_text(paragraph) for paragraph in element.iter(qn('p'))]


def classify_text(lines):
    """Allowlist decision for kept visible text, independent of source element identity."""
    lines = [line.strip() for line in lines if line.strip()]
    if not lines:
        return 'preserve', 'blank', None
    if all(RULE.fullmatch(line) for line in lines):
        return 'preserve', 'rule', None
    if ANSWER.search('\n'.join(lines)):
        return 'remove', None, '受信规则剔除旧答案/解析文字'
    if all(_is_label(line) or RULE.fullmatch(line) for line in lines):
        return 'preserve', 'label', None
    if all(INSTRUCTION.fullmatch(line) for line in lines):
        return 'preserve', 'instruction', None
    excerpt = ''.join(lines)[:12] + '…'
    return None, '无法确定归属的保留区可见文字：' + excerpt, None


def _classify_block(index, block_id):
    element = index['elements']['blocks'][block_id]
    tags = _tags(element)
    if tags & OBJECT:
        return None, '保留区含图片、嵌入对象或文本框', None
    if tags & HIDDEN:
        return None, '保留区含隐藏文字，无法确认是否属于旧答案', None
    if tags & REVISION:
        return None, '保留区含修订标记，无法确认可见内容归属', None
    return classify_text(_block_texts(index, block_id))


def classify_frame(index, block_ids):
    """Classify every kept frame block; unknown visible content blocks the export."""
    preserve, remove, reasons = {}, {}, []
    for block_id in block_ids:
        action, form, reason = _classify_block(index, block_id)
        if action == 'preserve':
            preserve[block_id] = {'form': form}
        elif action == 'remove':
            remove[block_id] = reason
        else:
            reasons.append({'block_id': block_id, 'reason': form})
    if reasons:
        raise InplaceUnsupported(reasons)
    return {'preserve': preserve, 'remove': remove}


def apply_paper_answer_notice(blocks, coverage, spec):
    from services.draft_first.paper_delivery import PAPER_ANSWER_NOTICE, PAPER_ONLY, delivery_mode
    if delivery_mode(spec or {}) != PAPER_ONLY:
        return
    from .render import set_paragraph_text
    for row in coverage:
        if row['action'] != 'preserve' or row.get('form') != 'instruction':
            continue
        for paragraph in blocks[row['block_id']].iter(qn('p')):
            if INSTRUCTION.fullmatch(own_text(paragraph).strip()):
                set_paragraph_text(paragraph, PAPER_ANSWER_NOTICE)


def _is_label(line):
    if not LABEL_TOKEN.search(line):
        return False
    rest = LABEL_TOKEN.sub('', line)
    return bool(re.fullmatch(r'[\s_＿\-—]*', rest))


def _visible_tokens(root):
    return re.findall(r'[\u4e00-\u9fff]+',
                      ''.join(text.text or '' for text in root.iter(qn('t'))))


def _audit_part(name, root, allowed_tokens):
    tags = _tags(root)
    if tags & HIDDEN:
        raise InplaceUnsupported([{'block_id': name, 'reason': '页眉页脚含隐藏文字，不能作为学生文件'}])
    if tags & REVISION:
        raise InplaceUnsupported([{'block_id': name, 'reason': '页眉页脚含修订标记，不能作为学生文件'}])
    visible = ''.join(text.text or '' for text in root.iter(qn('t')))
    if ANSWER.search(visible):
        raise InplaceUnsupported([{'block_id': name, 'reason': '页眉页脚含旧答案文字，不能作为学生文件'}])
    for token in _visible_tokens(root):
        if token in allowed_tokens or any(token in item for item in allowed_tokens):
            continue
        raise InplaceUnsupported([{'block_id': name,
                                   'reason': '页眉页脚含无法归属的文字：' + token[:20]}])


def audit_header_footer(source, index, title_suffix):
    """Only page-number framework text and the public title suffix may stay in headers/footers."""
    allowed = {'第', '页', '共', title_suffix} if title_suffix else {'第', '页', '共'}
    with ZipFile(BytesIO(source)) as package:
        for name in index['package']['headers'] + index['package']['footers']:
            _audit_part(name, ET.fromstring(package.read(name)), allowed)
    return {'parts': index['package']['headers'] + index['package']['footers'],
            'allowed_tokens': sorted(allowed)}
