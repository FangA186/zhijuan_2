"""Mechanical checks for in-place Word output; visual/WPS review stays separate."""
import re
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile
from lxml import etree as ET
from .inventory import read_source, qn, own_text

NS = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}


def _part_hashes(data, prefix):
    with ZipFile(BytesIO(data)) as package:
        names = [n for n in package.namelist() if n.startswith(prefix) and not n.endswith('/')]
        return {name: sha256(package.read(name)).hexdigest() for name in names}


def _tokens(text):
    chinese = re.findall(r'[\u4e00-\u9fff]{8,}', text)
    latin = re.findall(r'[A-Za-z]{10,}', text)
    return chinese + latin


def assert_inplace_output(source, output, plan, content, spec, scoring=None, *, show_scores=False):
    """Hard safety/structure failures raise; pending visual or field work is returned."""
    from services.draft_first.word_quality import assert_word_output
    assert_word_output(source, output, content, scoring=scoring if show_scores else None)
    with ZipFile(BytesIO(output)) as package:
        names = set(package.namelist())
        root = ET.fromstring(package.read('word/document.xml'))
    index = read_source(source)
    _assert_preserved_frame(source, output, plan, names)
    _assert_header_footer_output(output, plan)
    _assert_no_old_objects(index, root, names, plan)
    _assert_frame_safety(index, root, plan, content, spec)
    _assert_no_old_text(index, root, plan, content)
    _assert_metadata(root, plan, content, scoring, spec)
    if plan['unsupported']:
        raise ValueError('原位替换尚有未支持对象')
    return _report(plan, content, scoring, root, names)


def _assert_preserved_frame(source, output, plan, names):
    expected = {**plan['preserve']['footer_hashes'], **plan['preserve']['header_hashes']}
    actual = {name for name in names
              if name.startswith(('word/header', 'word/footer'))}
    if actual != set(expected):
        raise ValueError('卷头页脚部件集合与计划不一致：' +
                         ','.join(sorted(actual ^ set(expected))))
    for prefix in ('word/footer', 'word/header'):
        for name, digest in _part_hashes(output, prefix).items():
            if expected.get(name) != digest:
                raise ValueError('卷头页脚未按计划保留：' + name)
    from services.draft_first.template_quality import geometry_signature
    if geometry_signature(source) != geometry_signature(output):
        raise ValueError('纸张或分栏等页面几何被改变')


def _assert_header_footer_output(output, plan):
    """Re-audit the packed output; compile-time source audit alone is not evidence."""
    from .header_footer import audit_header_footer_bytes
    with ZipFile(BytesIO(output)) as package:
        names = [name for name in package.namelist()
                 if name.startswith(('word/header', 'word/footer'))]
        parts = {name: package.read(name) for name in names}
    audit = audit_header_footer_bytes({name: parts[name]
                                       for name in plan['header_footer']['parts']
                                       if name in parts},
                                      plan['header_footer']['titles'])
    if set(audit['parts']) != set(plan['header_footer']['parts']):
        raise ValueError('最终输出页眉页脚部件未全部审计')


def _assert_no_old_objects(index, root, names, plan):
    frame_blocks = [index['elements']['blocks'][block_id] for block_id in plan['preserve']['block_ids']]
    frame_embeddings = sum(1 for block in frame_blocks for node in block.iter()
                           if node.tag.rsplit('}', 1)[-1] in {'object', 'OLEObject'})
    body_objects = sum(1 for node in root.iter() if node.tag.rsplit('}', 1)[-1] in
                       {'object', 'OLEObject', 'altChunk', 'dataBinding'})
    if body_objects > frame_embeddings:
        raise ValueError('新卷正文仍含旧题嵌入对象')
    embeddings = {name for name in names if name.startswith('word/embeddings/')}
    referenced = {value for node in root.iter() for key, value in node.attrib.items()
                  if key.startswith('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}')}
    old_ids = {rid for section in plan['sections'] for question in section['questions']
               for rid in question['owned']['relationship_ids']}
    if old_ids & referenced:
        raise ValueError('旧题对象关系仍被新卷引用')
    if embeddings and not frame_embeddings:
        raise ValueError('新卷仍打包旧题嵌入对象文件')


ANSWER_MARKERS = ('参考答案', '答案与解析', '评分标准', '评分细则', '评分参考', '解析：')


def _allowed_text(plan, content):
    from services.draft_first.template_quality import normalized
    allowed = normalized(''.join(node.get('text') or '' for node in content['nodes']))
    allowed += normalized(content['title'])
    for field in plan['metadata']['fields']:
        allowed += normalized(field.get('value') or '')
    return allowed


def _assert_frame_safety(index, root, plan, content, spec):
    """Kept frame blocks must stay; removed answer text and marker words must be gone."""
    from services.draft_first.template_quality import normalized
    blocks = index['elements']['blocks']
    from .safety import apply_paper_answer_notice
    apply_paper_answer_notice(blocks, plan['coverage'], spec)
    body = root.find(qn('body'))
    fingerprints = {sha256(ET.tostring(element, method='c14n')).hexdigest()
                    for element in body if element.tag != qn('sectPr')}
    for row in plan['coverage']:
        if row['action'] == 'preserve':
            digest = sha256(ET.tostring(blocks[row['block_id']], method='c14n')).hexdigest()
            if digest not in fingerprints:
                raise ValueError('允许保留的框架区块被改动或删除：' + row['block_id'])
    allowed = _allowed_text(plan, content)
    output_text = normalized(''.join(root.xpath('//w:t/text()', namespaces=NS)))
    for row in plan['coverage']:
        if row['action'] != 'remove':
            continue
        text = normalized(_block_text(blocks[row['block_id']]))
        if text and text not in allowed and text in output_text:
            raise ValueError('旧答案/解析文字残留：' + row['block_id'])
    present = [marker for marker in ANSWER_MARKERS
               if normalized(marker) in output_text and normalized(marker) not in allowed]
    if present:
        raise ValueError('学生卷出现旧答案标记：' + present[0])


def _block_text(block):
    if block.tag == qn('p'):
        return own_text(block)
    return ''.join(own_text(paragraph) for paragraph in block.iter(qn('p')))


def _assert_no_old_text(index, root, plan, content):
    from services.draft_first.template_quality import normalized
    allowed = _allowed_text(plan, content)
    blocks = index['elements']['blocks']
    for block_id in plan['preserve']['block_ids'] + plan['preserve']['updated_block_ids']:
        allowed += normalized(_block_text(blocks[block_id]))
    output_text = normalized(''.join(root.xpath('//w:t/text()', namespaces=NS)))
    for section in plan['sections']:
        for question in section['questions']:
            old = ''.join(_block_text(blocks[block_id]) for block_id in question['block_ids'])
            for token in _tokens(old):
                if normalized(token) not in allowed and normalized(token) in output_text:
                    raise ValueError('旧题文字残留：' + token[:20])


def _assert_metadata(root, plan, content, scoring, spec, output_text=None):
    from services.draft_first.template_quality import normalized
    text = normalized(''.join(root.xpath('//w:t/text()', namespaces=NS)))
    if normalized(content['title']) not in text:
        raise ValueError('新卷标题缺失')
    for field in plan['metadata']['fields']:
        if field['action'] == 'preserve':
            continue
        value = normalized(field.get('value') or '')
        if value and value not in text:
            raise ValueError('卷头字段缺失：' + field['field'])
    summary = next((field['value'] for field in plan['metadata']['fields']
                    if field['field'] == 'summary'), '')
    if summary and re.search(r'共\s*\d+\s*页', summary):
        raise ValueError('卷头综合说明仍写死源卷页数')
    known = [item for item in (scoring or {}).get('items', [])
             if item.get('status') == 'KNOWN' and item.get('points_x100') is not None]
    if not known and re.search(r'满分\s*\d+\s*分', ''.join(
            field.get('value') or '' for field in plan['metadata']['fields'])):
        raise ValueError('无分值初稿的卷头仍声明满分')


def _report(plan, content, scoring, root, names):
    from services.draft_first.template_quality import normalized
    warnings, checks = [], []
    pending = list(plan.get('page_fields', {}).get('pending', '').split('；') if plan.get('page_fields') else [])
    warnings.extend([item for item in pending if item])
    for field in plan['metadata']['fields']:
        if field['field'] == 'author' and not field.get('adopted'):
            warnings.append(field.get('notice') or '来源署名尚未沿用，卷头显示占位')
    text = ''.join(root.xpath('//w:t/text()', namespaces=NS))
    if re.search(r'满分\s*\d+\s*分', normalized(text)) and not [
            item for item in (scoring or {}).get('items', [])
            if item.get('status') == 'KNOWN' and item.get('points_x100') is not None]:
        warnings.append('当前内容仍含已定满分说明，与无分值初稿不一致；需修订内容或评分后再定稿')
    removed = len([row for row in plan['coverage'] if row['action'] == 'remove'])
    if removed:
        warnings.append(f'按受信规则剔除旧答案/解析内容 {removed} 处；学生文件不含原文')
    checks = ['源包安全校验', '页面几何一致', '卷头页脚保留', '保留区归属与形式',
              '旧题对象与旧答案清除', '公共标题与卷头字段', '公开节点书签与作答留白',
              '新题内容覆盖']
    return {'status': 'REVIEW', 'word_only': True, 'checks': checks, 'issues': [],
            'warnings': warnings, 'image_count': sum(n['kind'] == 'image' for n in content['nodes']),
            'question_count': plan['counts']['questions'],
            'section_count': plan['counts']['sections'],
            'removed_blocks': removed}
