"""Retain physical layout sources privately until a teacher reviews them."""
import copy
import xml.etree.ElementTree as ET
import io
import zipfile

from .source_coverage import WORD, MATH


def has_complex_docx_layout(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        root = ET.fromstring(archive.read('word/document.xml'))
    return any(node.tag in {WORD + 'tbl', MATH + 'oMath', MATH + 'oMathPara'} for node in root.iter())


def visual_source(asset_id, page, preview_asset_id, prefix):
    source_id = f'{prefix}-p{page}-visual'
    return {'source_id': source_id, 'asset_id': asset_id, 'page': page,
            'paragraph_id': source_id, 'bbox': None, 'kind': 'image',
            'asset_ref': preview_asset_id, 'visual_fallback': True, 'needs_review': True,
            'text': '原页视觉内容待核对：文字提取可能遗漏公式、表格或配图；整页可能混有答案，请对照后决定归属。'}


def add_visual_review(payload, segments):
    """Model never classifies whole-page fallbacks; trusted service inserts the review gate."""
    result = copy.deepcopy(payload)
    document = result['document']
    existing = {item['source_id'] for item in document['source_handling']}
    for source in segments:
        if not source.get('visual_fallback'):
            handling = next((item for item in document['source_handling']
                             if item['source_id'] == source['source_id']), None)
            if (source.get('kind') == 'image' and source.get('anchor_mode') != 'inline'
                    and handling and handling['disposition'] == 'document'):
                document['unresolved'].append({'id': f"image-placement:{source['source_id']}",
                    'kind': 'manual_review', 'node_id': handling.get('node_id'), 'field': None,
                    'reason': '这张配图的题目归属需要核对：浮动或未定位图片可能不属于其锚定段落。请对照原件，必要时在卷面调整配图归属。',
                    'source_ids': [source['source_id']]})
            continue
        sid = source['source_id']
        if sid in existing:
            raise ValueError('AI不得提前分类需要教师核对的整页图像')
        anchor = {key: source.get(key) for key in ('asset_id', 'page', 'paragraph_id', 'bbox')}
        result['unclassified'].append({'source_id': sid, 'text': source['text'],
            'source_anchor': anchor, 'kind': 'image', 'asset_id': source['asset_ref']})
        document['source_handling'].append({'source_id': sid, 'disposition': 'unclassified',
            'node_id': None, 'reason': source['text'], 'teacher_acknowledged': False})
        document['unresolved'].append({'id': f'review:{sid}', 'kind': 'unclassified_source',
            'node_id': None, 'field': None, 'reason': source['text'], 'source_ids': [sid]})
    return result
