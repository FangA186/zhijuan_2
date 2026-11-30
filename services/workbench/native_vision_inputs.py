"""Read labelled image bytes from the immutable Word for the isolated parser only."""
import base64
import hashlib
from io import BytesIO
import posixpath
from zipfile import ZipFile

from lxml import etree as ET
from PIL import Image

from .native_template_workflow import native_source
from services.reference_layout.native_manifest import native_source_inventory

from services.api.settings import settings

MAX_IMAGES = settings.vision_max_images
MAX_IMAGE_BYTES = settings.vision_max_bytes
MAX_IMAGE_PIXELS = settings.vision_max_pixels


def parser_vision_inputs(bundle, job, *, allowed_images=None):
    normalization = (job.get('semantic_original_native') or {}).get('source_normalization') or job.get('source_normalization')
    source = native_source(bundle, normalization=normalization)
    if source is None:
        return ()
    inventory = native_source_inventory(source)
    allowed = job.get('repair_plan', {}).get('image_stem_repairs') if job.get('repair_attempt') else None
    selected = [(part['paragraph_id'], rid) for part in inventory['paragraphs']
        for rid in part['image_relationship_ids']
        if (allowed is None or part['paragraph_id'] in allowed)
        and (allowed_images is None or (part['paragraph_id'], rid) in allowed_images)]
    if len(selected) > MAX_IMAGES:
        raise ValueError('NATIVE_VISION_TOO_MANY_IMAGES')
    result, total = [], 0
    with ZipFile(BytesIO(source)) as package:
        root = ET.fromstring(package.read('word/_rels/document.xml.rels'),
            ET.XMLParser(resolve_entities=False, no_network=True))
        relations = {item.get('Id'): item for item in root}
        for paragraph_id, rid in selected:
            relation = relations.get(rid)
            if relation is None or relation.get('TargetMode') == 'External':
                raise ValueError('NATIVE_VISION_UNTRUSTED_SOURCE')
            target = posixpath.normpath('word/' + relation.get('Target', ''))
            if not target.startswith('word/media/'):
                raise ValueError('NATIVE_VISION_UNTRUSTED_SOURCE')
            data = package.read(target)
            total += len(data)
            if total > MAX_IMAGE_BYTES:
                raise ValueError('NATIVE_VISION_TOO_LARGE')
            with Image.open(BytesIO(data)) as picture:
                if picture.format not in {'PNG', 'JPEG'} or picture.width * picture.height > MAX_IMAGE_PIXELS:
                    raise ValueError('NATIVE_VISION_UNSUPPORTED_IMAGE')
                media_type = 'image/png' if picture.format == 'PNG' else 'image/jpeg'
                picture.verify()
            result.append({'paragraph_id': paragraph_id, 'relationship_id': rid,
                'sha256': hashlib.sha256(data).hexdigest(), 'media_type': media_type,
                'data_base64': base64.b64encode(data).decode('ascii')})
    return tuple(result)
