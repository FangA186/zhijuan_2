"""Header/footer field/text tokenizer: static text, cached results and page fields."""
import re
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile
from lxml import etree as ET
from .errors import InplaceUnsupported
from .inventory import qn

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
HIDDEN = {'vanish', 'webHidden', 'specVanish'}
REVISION = {'ins', 'del', 'delText', 'moveFrom', 'moveTo', 'commentReference'}
# Field formulas the dual-column page numbers require; no other Word field is allowed.
INSTRUCTIONS = {'', '=', 'PAGE', 'NUMPAGES', '=*2', '=*2-1', '*2', '*2-1'}
FRAMES = (
    re.compile(r'^(?:T?第(?:N|F)页共(?:N|F)页){1,2}$'),
    re.compile(r'^(?:T?Page(?:N|F)of(?:N|F)){1,2}$'),
    re.compile(r'^T?$'),
    re.compile(r'^(?:N|F)$'),
)
LITERALS = ('第', '页', '共', 'Page', 'of', '/')
DIGITS = re.compile(r'\d+')
WHITESPACE = re.compile(r'[\s\u3000]+')
CACHED = re.compile(r'^[\s\u3000]*\d*[\s\u3000]*$')


def _local(tag):
    return tag.rsplit('}', 1)[-1]


def _fail(part, reason, position=None, snippet=None):
    where = part + ('第%d段' % position if position is not None else '')
    detail = (part + (' 第%d段' % position if position is not None else '') + '：' + reason)
    if snippet is not None:
        detail += '：' + snippet
    return InplaceUnsupported([{'block_id': where, 'reason': detail}])


def _instruction(value):
    return WHITESPACE.sub('', value or '')


def _check_instruction(value, part, position):
    if _instruction(value) not in INSTRUCTIONS:
        raise _fail(part, '页眉页脚含未支持的域指令，不能作为学生文件', position)


def _titles(values):
    return sorted((WHITESPACE.sub('', value or '') for value in values if value),
                  key=len, reverse=True)


def _skeleton(raw, titles):
    """Tokenize static text: title (T), frame literals, digits (N); nothing else may remain."""
    kept = WHITESPACE.sub('', raw)
    tokens, position = [], 0
    while position < len(kept):
        for title in titles:
            if title and kept.startswith(title, position):
                tokens.append('T')
                position += len(title)
                break
        else:
            for literal in LITERALS:
                if kept.startswith(literal, position):
                    tokens.append(literal)
                    position += len(literal)
                    break
            else:
                match = DIGITS.match(kept, position)
                if not match:
                    return None, kept[position:position + 10]
                tokens.append('N')
                position = match.end()
    return ''.join(tokens), None


def _allowed(skeleton):
    return not skeleton or any(pattern.fullmatch(skeleton) for pattern in FRAMES)


def _cached(part, position, text, tokens):
    if not CACHED.fullmatch(text or ''):
        raise _fail(part, '页眉页脚域缓存含未知文字，不能按待核对放行', position)
    if (text or '').strip():
        if not tokens or tokens[-1] != 'F':
            tokens.append('F')


def _audit_paragraph(paragraph, part, position, titles):
    tokens, static, stack = [], [], []

    def flush():
        if not static:
            return
        raw = ''.join(static)
        skeleton, unknown = _skeleton(raw, titles)
        static.clear()
        if unknown is not None:
            if 'Page' in raw and 'of' in raw:
                raise _fail(part, '英文页码标题与当前标题不匹配，不能作为学生文件',
                            position, unknown + '…')
            raise _fail(part, '页眉页脚含未知可显示文字', position, unknown + '…')
        tokens.extend(skeleton)

    simple = set()
    for node in paragraph.iter(qn('fldSimple')):
        _check_instruction(node.get(qn('instr')), part, position)
        for descendant in node.iter():
            simple.add(descendant)
    for node in paragraph.iter():
        local = _local(node.tag)
        if local == 'fldChar':
            flush()
            kind = node.get(qn('fldCharType'))
            if kind == 'begin':
                stack.append({'instruction': '', 'result': False, 'separate': False})
            elif kind == 'separate':
                if not stack:
                    raise _fail(part, '页眉页脚域结构不完整', position)
                stack[-1]['result'] = True
            elif kind == 'end':
                if not stack:
                    raise _fail(part, '页眉页脚域结构不完整', position)
                _check_instruction(stack[-1]['instruction'], part, position)
                stack.pop()
        elif local == 'instrText':
            flush()
            if node in simple:
                _cached(part, position, node.text or '', tokens)
            elif stack and stack[-1]['result']:
                _cached(part, position, node.text or '', tokens)
            elif stack:
                stack[-1]['instruction'] += node.text or ''
            else:
                raise _fail(part, '页眉页脚域指令位置异常', position)
        elif local == 't':
            text = node.text or ''
            if node in simple or (stack and stack[-1]['result']):
                flush()
                _cached(part, position, text, tokens)
            else:
                static.append(text)
        elif local in {'tab', 'br', 'cr'}:
            if node in simple or (stack and stack[-1]['result']):
                flush()
                _cached(part, position, ' ', tokens)
            else:
                static.append(' ')
        elif local in {'noBreakHyphen', 'softHyphen'}:
            static.append('-')
    if stack:
        raise _fail(part, '页眉页脚域未闭合，不能作为学生文件', position)
    flush()
    skeleton = ''.join(tokens)
    if not _allowed(skeleton):
        reason = '页眉页脚文字不符合已支持的标题/页码框架'
        if 'Page' in skeleton and 'N' in skeleton and 'F' not in skeleton:
            reason = '英文页码为静态数字，不受支持；请使用PAGE/NUMPAGES域'
        raise _fail(part, reason, position, skeleton[:20])
