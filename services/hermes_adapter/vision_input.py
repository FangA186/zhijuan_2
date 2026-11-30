"""Use Hermes native user image parts; never serialize image bytes as prompt prose."""
import base64
import hashlib
import json
from io import BytesIO

from PIL import Image


def build_user_input(request, text):
    images = request.vision_inputs
    if not images:
        return text
    if request.role not in {'answer_layout_reader', 'material_image_reader', 'template_structure_parser', 'template_structure_repair', 'template_semantic_rebind'}:
        raise ValueError('PRIVATE_VISION_ROLE_FORBIDDEN')
    structure_role = request.role in {'template_structure_parser', 'template_structure_repair'}
    if not isinstance(images, (list, tuple)) or (not structure_role and len(images) > 12):
        raise ValueError('PRIVATE_VISION_COUNT_INVALID')
    content = [{'type': 'text', 'text': text}]
    total, seen = 0, set()
    label = '补充资料页图：' if request.role == 'material_image_reader' else '原卷私有图片，仅用于结构解析：'
    for image in images:
        if set(image) != {'paragraph_id', 'relationship_id', 'sha256', 'media_type', 'data_base64'}:
            raise ValueError('PRIVATE_VISION_FIELDS_INVALID')
        identity = (image['paragraph_id'], image['relationship_id'])
        if identity in seen:
            raise ValueError('PRIVATE_VISION_DUPLICATE')
        seen.add(identity)
        data = base64.b64decode(image['data_base64'], validate=True)
        total += len(data)
        if total > 6_000_000 or hashlib.sha256(data).hexdigest() != image['sha256']:
            raise ValueError('PRIVATE_VISION_INTEGRITY_INVALID')
        with Image.open(BytesIO(data)) as picture:
            media = {'PNG': 'image/png', 'JPEG': 'image/jpeg'}.get(picture.format)
            if media is None or media != image['media_type'] or picture.width * picture.height > 40_000_000:
                raise ValueError('PRIVATE_VISION_MEDIA_INVALID')
            picture.verify()
        content.extend([{'type': 'text', 'text': label +
            json.dumps({'paragraph_id': identity[0], 'relationship_id': identity[1]}, ensure_ascii=False)},
            {'type': 'image_url', 'image_url': {'url': f'data:{media};base64,' + image['data_base64'],
                'detail': 'high'}}])
    result = [{'role': 'user', 'content': content}]
    if len(json.dumps(result, ensure_ascii=False).encode()) > 9_000_000:
        raise ValueError('PRIVATE_VISION_REQUEST_TOO_LARGE')
    return result
