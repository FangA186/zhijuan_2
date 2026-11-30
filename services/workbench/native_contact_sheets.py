"""Lossless private image transport with exhaustive source-occurrence identities."""
import base64
import hashlib
from io import BytesIO
import posixpath
from zipfile import ZipFile

from lxml import etree as ET
from PIL import Image, ImageDraw
from services.reference_layout.native_manifest import native_source_inventory

MAX_BYTES = 6_000_000
MAX_SHEETS = 12
WIDTH = 4096
HEIGHT = 2400
GAP = 8
LABEL = 24


def source_images(source):
    """Only immutable internal raster relations; no OCR-based image selection."""
    images, seen = [], set()
    inventory = native_source_inventory(source)
    with ZipFile(BytesIO(source)) as package:
        root = ET.fromstring(package.read('word/_rels/document.xml.rels'),
            ET.XMLParser(resolve_entities=False, no_network=True))
        relations = {item.get('Id'): item for item in root}
        for paragraph in inventory['paragraphs']:
            for rid in paragraph['image_relationship_ids']:
                key = (paragraph['paragraph_id'], rid)
                if key in seen:
                    raise ValueError('NATIVE_CONTACT_OCCURRENCE_AMBIGUOUS')
                seen.add(key)
                relation = relations.get(rid)
                if relation is None or relation.get('TargetMode') == 'External':
                    raise ValueError('NATIVE_CONTACT_EXTERNAL_IMAGE')
                path = posixpath.normpath('word/' + relation.get('Target', ''))
                if not path.startswith('word/media/'):
                    raise ValueError('NATIVE_CONTACT_UNTRUSTED_IMAGE')
                data = package.read(path)
                with Image.open(BytesIO(data)) as original:
                    if original.format not in {'PNG', 'JPEG'} or original.width * original.height > 40_000_000:
                        raise ValueError('NATIVE_CONTACT_UNSUPPORTED_IMAGE')
                    original.load()
                    picture = original.convert('RGBA')
                images.append({'paragraph_id': key[0], 'relationship_id': rid,
                    'sha256': hashlib.sha256(data).hexdigest(), 'picture': picture})
    return images


def build_contact_sheets(source):
    images = source_images(source)
    sheets, mapping, tiles = [], [], []
    x, y, row_height = GAP, GAP, 0

    def flush():
        nonlocal tiles, x, y, row_height
        if not tiles:
            return
        index = len(sheets) + 1
        width = max(tx + item['picture'].width for item, tx, ty in tiles) + GAP
        height = max(ty + item['picture'].height for item, tx, ty in tiles) + GAP
        canvas = Image.new('RGBA', (width, height), 'white')
        draw = ImageDraw.Draw(canvas)
        for item, tx, ty in tiles:
            picture = item['picture']
            canvas.paste(picture, (tx, ty))
            draw.text((tx, ty - LABEL + 3), item['paragraph_id'] + ' / ' + item['relationship_id'], fill='black')
            if canvas.crop((tx, ty, tx + picture.width, ty + picture.height)).tobytes() != picture.tobytes():
                raise ValueError('NATIVE_CONTACT_PIXEL_IDENTITY_FAILED')
            mapping.append({key: item[key] for key in ('paragraph_id', 'relationship_id', 'sha256')} | {
                'sheet': index, 'bbox_px': [tx, ty, tx + picture.width, ty + picture.height],
                'rgba_sha256': hashlib.sha256(picture.tobytes()).hexdigest()})
        output = BytesIO()
        canvas.save(output, format='PNG', optimize=True)
        data = output.getvalue()
        sheets.append({'paragraph_id': f'contact-sheet-{index}', 'relationship_id': f'sheet{index}',
            'sha256': hashlib.sha256(data).hexdigest(), 'media_type': 'image/png',
            'data_base64': base64.b64encode(data).decode('ascii')})
        tiles, x, y, row_height = [], GAP, GAP, 0

    for item in images:
        width, height = item['picture'].size
        if width + GAP * 2 > WIDTH or height + GAP * 2 + LABEL > HEIGHT:
            raise ValueError('NATIVE_CONTACT_SINGLE_IMAGE_TOO_LARGE')
        if x + width + GAP > WIDTH:
            x, y, row_height = GAP, y + row_height + GAP, 0
        if y + LABEL + height + GAP > HEIGHT:
            flush()
        tiles.append((item, x, y + LABEL))
        x += width + GAP
        row_height = max(row_height, height + LABEL)
    flush()
    if len(sheets) > MAX_SHEETS or sum(len(base64.b64decode(s['data_base64'])) for s in sheets) > MAX_BYTES:
        raise ValueError('NATIVE_CONTACT_TRANSPORT_CAPACITY_EXCEEDED')
    if len(mapping) != len(images):
        raise ValueError('NATIVE_CONTACT_SOURCE_COVERAGE_FAILED')
    return tuple(sheets), {'algorithm': 'native-lossless-contact.v1', 'downsampled': False,
        'cropped': False, 'background': 'white-outside-tiles', 'source_image_count': len(images), 'tiles': mapping}
