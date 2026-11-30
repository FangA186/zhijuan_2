"""Trusted narrow student-fields images; never classify arbitrary question diagrams."""
from io import BytesIO
import hashlib
import posixpath
import re
from zipfile import ZipFile

from lxml import etree as ET
from PIL import Image

from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_model import NS

FIELDS = ('试室号', '班级', '姓名', '学号', '座号')
PUNCTUATION = re.compile(r'[\s:：;；,.，。|｜()（）\[\]【】_—\-·/\\]*\Z')
from services.reference_layout.native_printed_labels import MAIN as QUESTION


def student_fields(text):
    if not isinstance(text, str) or len(text) > 300: return None
    fields = re.findall('|'.join(FIELDS), text)
    if len(set(fields)) < 2 or len(fields) != len(set(fields)): return None
    remainder = re.sub('|'.join(FIELDS), '', text)
    return fields if PUNCTUATION.fullmatch(remainder) else None


def system_form_images(source, bundle):
    root, paragraphs = source_tree(source)
    first = next((index for index, paragraph in enumerate(paragraphs.values())
        if QUESTION.match(''.join(paragraph.xpath('.//w:t/text()', namespaces=NS)))), None)
    if first is None: return []  # A trusted first question boundary is mandatory.
    segments = [item for item in bundle.get('segments', []) if item.get('kind') == 'image' and not item.get('context_only')]
    assets = {item.get('asset_id'): item for item in bundle.get('assets', [])}
    from .upload_source_purposes import primary_original_assets
    originals = primary_original_assets(bundle)
    original_sha = originals[0].get('sha256') if len(originals) == 1 else None
    result = []
    with ZipFile(BytesIO(source)) as package:
        relations = {r.get('Id'): r for r in ET.fromstring(package.read('word/_rels/document.xml.rels'))}
        for index, (pid, paragraph) in enumerate(paragraphs.items()):
            if index >= first: break
            for ordinal, rid in enumerate(paragraph.xpath('.//a:blip/@r:embed', namespaces=NS), 1):
                matches = [s for s in segments if s.get('paragraph_id') == pid
                    and (s.get('image_relationship_id') == rid or (s.get('image_relationship_id') is None
                        and re.search(r'-i'+str(ordinal)+r'$', str(s.get('source_id', '')))))]
                if len(matches) != 1: continue
                segment = matches[0]; asset = assets.get(segment.get('asset_ref'))
                if not asset: continue
                fields = student_fields(segment.get('text'))
                if not fields: continue
                relation = relations.get(rid)
                if relation is None or relation.get('TargetMode') == 'External':
                    raise ValueError('SYSTEM_FORM_IMAGE_RELATION_UNTRUSTED')
                target = posixpath.normpath('word/' + relation.get('Target', ''))
                if not target.startswith('word/media/'): raise ValueError('SYSTEM_FORM_IMAGE_PATH_UNTRUSTED')
                raw = package.read(target)
                if (segment.get('source_image_sha256') != hashlib.sha256(raw).hexdigest()
                        or segment.get('source_original_sha256') != original_sha
                        or type(segment.get('image_ordinal')) is not int or segment['image_ordinal'] != ordinal):
                    raise ValueError('SYSTEM_FORM_OCR_SOURCE_BINDING_INVALID')
                with Image.open(BytesIO(raw)) as image:
                    if image.format not in {'PNG', 'JPEG'}: continue
                    width, height = image.size; image.verify()
                if not 0 < width / height < .2 or width * height > 40_000_000: continue
                from .native_binding_input_forms_geometry import rotated_form_geometry
                layout=rotated_form_geometry(raw,len(fields))
                proof = {'schema_version': 1, 'validator': 'native-system-student-fields.v1',
                    'source_sha256': hashlib.sha256(source).hexdigest(), 'original_source_sha256': original_sha,
                    'image_sha256': hashlib.sha256(raw).hexdigest(), 'paragraph_id': pid, 'relationship_id': rid,
                    'image_ordinal': ordinal, 'source_id': segment['source_id'], 'ocr_asset_id': segment['asset_ref'],
                    'fields': fields, 'width_px': width, 'height_px': height, 'layout':layout,
                    'selector': 'context/student_fields', 'kind': 'system_student_fields',
                    'before_first_question': True, 'ocr_fields_only': True}
                if not original_sha: raise ValueError('SYSTEM_FORM_ORIGINAL_SOURCE_HASH_REQUIRED')
                result.append(proof)
    return result


def attach_system_form_input(payload, source, bundle):
    images = system_form_images(source, bundle)
    payload['trusted_system_images'] = images
    if images:
        payload['trusted_system_image_rules'] = [
            'These service-verified images contain student identity fields only, not question content.',
            'Bind each exact paragraph/rId to context/student_fields; do not add a question diagram or component role.',
            'The trusted renderer creates fresh whitelisted field labels and empty response lines, never copies source pixels.',
            'Do not infer student identities or answers. All other image and semantic guards remain unchanged.']
    return images
