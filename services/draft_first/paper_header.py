"""Trusted 命题人 selection: normalize, validate and resolve against the frozen source."""
import re
from .word_inplace.errors import InplaceUnsupported

MODES = ('source', 'custom', 'blank')
NAME = re.compile(r'^[\u4e00-\u9fffA-Za-z0-9 ·.\-—_()（）]+$')
AUTHOR_PREFIX = re.compile(r'^.*?(?:命题人|出题人|作者|署名)\s*[：:]\s*')


def normalize_author_selection(mode, name=None):
    """Return a cleaned author name, or None for blank/source selection."""
    if mode not in MODES:
        raise ValueError('署名选择方式无效')
    clean = '' if name is None else str(name).strip()
    if mode == 'custom':
        if not clean or len(clean) > 40 or not NAME.fullmatch(clean):
            raise ValueError('署名请填写 1–40 个中英文、数字或常用符号字符')
        return clean
    if clean:
        raise ValueError('该署名方式不接受自定义姓名')
    return None


def resolve_author(field, spec, source_sha):
    """Apply the saved selection; a stale source selection falls back to a named placeholder."""
    selection = ((spec or {}).get('paper_header') or {}).get('author') or {}
    mode = selection.get('mode')
    placeholder = {'action': 'clear', 'value': '命题人：________', 'adopted': False,
                   'source_text': field['source_text'], 'mode': mode or 'unset'}
    if mode == 'blank':
        return {**placeholder, 'notice': None}
    if mode == 'custom':
        name = selection.get('name')
        try:
            name = normalize_author_selection('custom', name)
        except ValueError as exc:
            return {**placeholder, 'notice': str(exc)}
        return {'action': 'replace', 'value': '命题人：' + name, 'adopted': True,
                'source_text': field['source_text'], 'mode': 'custom',
                'selected_name': name, 'notice': None}
    if mode == 'source':
        if selection.get('source_sha256') != source_sha:
            return {**placeholder,
                    'notice': '来源卷已变化，沿用署名失效，请重新选择'}
        name = _source_name(selection.get('source_text') or field['source_text'])
        if not name:
            return {**placeholder, 'notice': '来源卷未识别到可沿用的署名'}
        return {'action': 'replace', 'value': '命题人：' + name, 'adopted': True,
                'source_text': field['source_text'], 'mode': 'source',
                'selected_name': name, 'notice': None}
    return {**placeholder, 'mode': 'unset',
            'notice': '来源署名尚未设置，预览显示占位'}


def _source_name(text):
    clean = AUTHOR_PREFIX.sub('', (text or '').strip())
    clean = re.sub(r'[_＿\s]+$', '', clean).strip()
    if not clean or len(clean) > 40 or not NAME.fullmatch(clean):
        return None
    return clean


def source_author(docx_bytes):
    """Read the visible 命题人 line from the frozen original Word, or None."""
    from .word_inplace.inventory import read_source
    from .word_inplace.metadata import detect
    try:
        index = read_source(docx_bytes)
        header = detect(index, {})
    except Exception:
        return None
    field = next((item for item in header.get('fields', [])
                  if item['field'] == 'author'), None)
    return field['source_text'] if field else None
