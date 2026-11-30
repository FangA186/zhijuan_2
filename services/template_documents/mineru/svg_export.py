"""Normalize MinerU vector figures inside its existing offline, credential-free sandbox."""
import base64
from io import BytesIO
import json
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET

MAX_PIXELS = 40_000_000
UNITS = {'': 1, 'px': 1, 'pt': 96 / 72, 'mm': 96 / 25.4, 'cm': 96 / 2.54, 'in': 96}


def invalid():
    raise ValueError('MINERU_IMAGE_INVALID')


def dimensions(root):
    view = re.split(r'[\s,]+', root.get('viewBox', '').strip())
    fallback = view[2:] if len(view) == 4 else ['', '']
    values = []
    for index, name in enumerate(('width', 'height')):
        value = root.get(name) or fallback[index]
        match = re.fullmatch(r'([0-9]+(?:\.[0-9]+)?)(px|pt|mm|cm|in)?', value.strip())
        if not match:
            invalid()
        size = float(match[1]) * UNITS[match[2] or ''] * 2
        if not math.isfinite(size) or not 0 < size <= 20000:
            invalid()
        values.append(math.ceil(size))
    if values[0] * values[1] > MAX_PIXELS:
        invalid()
    return values


def validate_svg(data):
    if len(data) > 2 * 1024 * 1024 or any(token in data.upper() for token in (b'<!DOCTYPE', b'<!ENTITY', b'<?XML-STYLESHEET')):
        invalid()
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        invalid()
    if root.tag.rsplit('}', 1)[-1] != 'svg':
        invalid()
    for node in root.iter():
        tag = node.tag.rsplit('}', 1)[-1].lower()
        if tag in {'script', 'foreignobject', 'iframe', 'animate', 'set'}:
            invalid()
        values = list(node.attrib.values())
        if tag == 'style':
            values.append(node.text or '')
        for key, value in node.attrib.items():
            local = key.rsplit('}', 1)[-1].lower()
            if local.startswith('on'):
                invalid()
            if local == 'href' and not re.fullmatch(r'#[\w.:-]+', value):
                match = re.fullmatch(r'data:image/(png|jpeg);base64,([A-Za-z0-9+/=\s]+)', value)
                if tag != 'image' or not match:
                    invalid()
                try:
                    from PIL import Image
                    raw = base64.b64decode(re.sub(r'\s', '', match[2]), validate=True)
                    with Image.open(BytesIO(raw)) as image:
                        if image.format != {'png': 'PNG', 'jpeg': 'JPEG'}[match[1]] or image.width * image.height > MAX_PIXELS:
                            invalid()
                        image.verify()
                except Exception:
                    invalid()
        for value in values:
            if '\\' in value or '@import' in value.lower() or '@font-face' in value.lower():
                invalid()
            for target in re.findall(r'url\s*\(([^)]*)\)', value, flags=re.I):
                if not re.fullmatch(r'#[\w.:-]+', target.strip().strip('\'"')):
                    invalid()
    return dimensions(root)


def normalize_svg_assets(export: Path, render=None):
    export = export.resolve()
    if render is None:
        from resvg_py import svg_to_bytes
        render = svg_to_bytes
    manifest = export / 'middle_json.json'
    data = json.loads(manifest.read_bytes())
    converted = {}

    def walk(node):
        if isinstance(node, list):
            for child in node:
                walk(child)
        elif isinstance(node, dict):
            path = node.get('image_path')
            if isinstance(path, str) and path.lower().endswith('.svg'):
                source = (export / path).resolve()
                if not source.is_relative_to(export.resolve()) or not source.is_file() or source.stat().st_size > 2 * 1024 * 1024:
                    invalid()
                if path not in converted:
                    raw = source.read_bytes()
                    width, height = validate_svg(raw)
                    target = source.with_name(source.name + '.rendered.png')
                    if target.exists():
                        invalid()
                    target.write_bytes(render(svg_string=raw.decode('utf-8'), width=width, height=height, log_information=False))
                    converted[path] = target.relative_to(export).as_posix()
                node['image_path'] = converted[path]
            for child in node.values():
                if isinstance(child, (dict, list)):
                    walk(child)
    walk(data)
    data['vector_images_converted'] = len(converted)
    manifest.write_text(json.dumps(data, ensure_ascii=False))
    return len(converted)
