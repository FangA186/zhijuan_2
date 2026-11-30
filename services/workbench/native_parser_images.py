"""Join existing private OCR records to real OOXML image anchors, never guess."""
from io import BytesIO
import posixpath
import re
from zipfile import ZipFile

from lxml import etree as ET
from PIL import Image


def attach_private_images(inventory, source, bundle):
    segments = [item for item in bundle.get('segments', []) if item.get('kind') == 'image'
        and item.get('paragraph_id') and not item.get('visual_fallback')
        and (not item.get('mineru_type') or item.get('image_relationship_id'))]
    index = {}
    for item in segments:
        ordinal = re.search(r'-i([1-9][0-9]*)$', str(item.get('source_id', '')))
        if not ordinal: raise ValueError('NATIVE_IMAGE_OCR_ANCHOR_AMBIGUOUS：原图OCR缺少稳定图片序号')
        number = int(ordinal.group(1))
        if item.get('image_ordinal', number) != number:
            raise ValueError('NATIVE_IMAGE_OCR_ANCHOR_AMBIGUOUS：原图序号元数据不一致')
        key = (item['paragraph_id'], number)
        if key in index: raise ValueError('NATIVE_IMAGE_OCR_ANCHOR_AMBIGUOUS：同一原图位置有多条OCR记录')
        index[key] = item
    if not any(item['image_relationship_ids'] for item in inventory['paragraphs']): return inventory
    assets = {item['asset_id']: item for item in bundle.get('assets', [])}
    with ZipFile(BytesIO(source)) as package:
        path = 'word/_rels/document.xml.rels'
        root = ET.fromstring(package.read(path), ET.XMLParser(resolve_entities=False, no_network=True))
        relationships = {item.get('Id'): item for item in root}
        for paragraph in inventory['paragraphs']:
            paragraph['private_images'] = []
            for ordinal, rid in enumerate(paragraph['image_relationship_ids'], 1):
                item = index.get((paragraph['paragraph_id'], ordinal))
                if not item or not item.get('asset_ref') or item['asset_ref'] not in assets:
                    raise ValueError('NATIVE_IMAGE_OCR_SOURCE_MISSING：原图与可信OCR/资产记录无法唯一对应')
                if item.get('image_relationship_id', rid) != rid:
                    raise ValueError('NATIVE_IMAGE_OCR_ANCHOR_AMBIGUOUS：原图关系元数据不一致')
                relation = relationships.get(rid)
                if relation is None or relation.get('TargetMode') == 'External':
                    raise ValueError('NATIVE_IMAGE_SOURCE_UNSUPPORTED：原图外链或关系缺失')
                target = posixpath.normpath('word/' + relation.get('Target', ''))
                if not target.startswith('word/media/'): raise ValueError('NATIVE_IMAGE_SOURCE_UNSUPPORTED')
                with Image.open(BytesIO(package.read(target))) as image:
                    if image.width * image.height > 40_000_000: raise ValueError('NATIVE_IMAGE_TOO_LARGE')
                    width, height = image.size
                text = item.get('text') or ''
                readable = bool(text.strip() and text != '原件内嵌图像；保留图像，不补造内容。')
                paragraph['private_images'].append({'relationship_id': rid, 'image_ordinal': ordinal,
                    'source_id': item['source_id'], 'asset_ref': item['asset_ref'],
                    'private_ocr_text': text if readable else None, 'ocr_readable': readable,
                    'intrinsic_width_px': width, 'intrinsic_height_px': height})
    return inventory
