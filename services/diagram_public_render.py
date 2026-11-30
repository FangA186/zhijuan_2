"""Deterministic public learning figures; no network, SVG or answer input."""
from io import BytesIO
import json
from pathlib import Path
import re

from PIL import Image, ImageDraw, ImageFont

PREFIX = '公开图：'
FONT_PATHS = ('/System/Library/Fonts/Supplemental/Songti.ttc',
    '/System/Library/Fonts/Supplemental/Arial Unicode.ttf',
    '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
    '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')


def _text(value, limit, *, empty=False):
    if not isinstance(value, str) or len(value) > limit or (not empty and not value.strip()):
        raise ValueError('Invalid public diagram text')
    if any(ord(character) < 32 for character in value):
        raise ValueError('Control characters are not allowed in diagrams')
    return value


def validate_spec(spec):
    if not isinstance(spec, dict):
        raise ValueError('Invalid public diagram specification')
    kind = spec.get('kind')
    if kind == 'scientific':
        from .scientific_diagrams import validate_spec as validate_scientific
        return validate_scientific(spec)
    if kind == 'pinyin':
        if set(spec) != {'kind', 'syllables', 'blank_count'}:
            raise ValueError('Pinyin accepts public syllables and empty boxes only')
        syllables = spec['syllables']
        if not isinstance(syllables, list) or not 1 <= len(syllables) <= 8:
            raise ValueError('Pinyin syllable count out of range')
        if type(spec['blank_count']) is not int or spec['blank_count'] != len(syllables):
            raise ValueError('Pinyin empty box count must match syllables')
        for syllable in syllables:
            if not isinstance(syllable, str) or not re.fullmatch(r'[a-züāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜêńňǹḿ]{1,10}', syllable):
                raise ValueError('Pinyin must contain lowercase public syllables, never target Hanzi')
    elif kind == 'dialogue':
        if set(spec) != {'kind', 'left', 'right'}:
            raise ValueError('Invalid dialogue fields')
        _text(spec['left'], 32)
        _text(spec['right'], 32)
    elif kind == 'mind_map':
        if set(spec) != {'kind', 'nodes', 'edges'}:
            raise ValueError('Invalid mind map fields')
        nodes, edges = spec['nodes'], spec['edges']
        if not isinstance(nodes, list) or not 1 <= len(nodes) <= 10:
            raise ValueError('Mind map node count out of range')
        ids = set()
        for node in nodes:
            if not isinstance(node, dict) or set(node) != {'id', 'text', 'blank'}:
                raise ValueError('Invalid mind map node')
            _text(node['id'], 24)
            _text(node['text'], 14, empty=True)
            if node['id'] in ids or type(node['blank']) is not bool:
                raise ValueError('Duplicate mind map node or invalid blank')
            if node['blank'] and node['text'] or not node['blank'] and not node['text'].strip():
                raise ValueError('Blank nodes must not contain target answers')
            ids.add(node['id'])
        if not isinstance(edges, list) or len(edges) > 20:
            raise ValueError('Mind map edge count out of range')
        seen = set()
        for edge in edges:
            if not isinstance(edge, dict) or set(edge) != {'from', 'to'}:
                raise ValueError('Invalid mind map edge')
            pair = (edge['from'], edge['to'])
            if pair in seen or pair[0] not in ids or pair[1] not in ids or pair[0] == pair[1]:
                raise ValueError('Invalid or duplicate mind map edge')
            seen.add(pair)
    else:
        raise ValueError('Unsupported public diagram kind')
    if kind == 'pinyin':
        description = '拼音 ' + ' '.join(spec['syllables']) + f'；书写空格{spec["blank_count"]}个'
    elif kind == 'dialogue':
        description = f'左：{spec["left"]} 右：{spec["right"]}'
    else:
        description = '；'.join(node['id'] + '=' + ('〔留空〕' if node['blank'] else node['text'])
            for node in spec['nodes']) + '；连线：' + '，'.join(
            edge['from'] + '→' + edge['to'] for edge in spec['edges'])
    alt = PREFIX + description
    if len(alt) > 500:
        raise ValueError('Public semantic alt exceeds supported contract')
    return alt


def _font(size, text=None):
    for path in FONT_PATHS:
        if not Path(path).is_file(): continue
        font = ImageFont.truetype(path, size)
        if text is not None:
            try: _require_glyphs(font, text)
            except ValueError: continue
        return font
    raise ValueError('Public diagram font unavailable for requested characters')


def _require_glyphs(font, text):
    missing = font.getmask(chr(0x10FFFF))
    signature = (missing.size, bytes(missing))
    for character in set(text) - {' '}:
        mask = font.getmask(character)
        if (mask.size, bytes(mask)) == signature:
            raise ValueError('Public diagram font cannot render requested character')


def _box(draw, coordinates, text, size=24):
    draw.rectangle(coordinates, outline='black', width=2)
    x0, y0, x1, y1 = coordinates
    font, lines, line = _font(size), [], ''
    _require_glyphs(font, text)
    for character in text:
        if draw.textlength(line + character, font=font) > x1 - x0 - 16:
            lines.append(line)
            line = character
        else:
            line += character
    lines.append(line)
    if len(lines) * (size + 4) > y1 - y0 - 12:
        raise ValueError('Public diagram text exceeds fixed readable box')
    for index, line in enumerate(lines):
        width = draw.textlength(line, font=font)
        draw.text(((x0 + x1 - width) / 2, y0 + 6 + index * (size + 4)), line,
            font=font, fill='black')


def render_public_diagram(spec):
    if isinstance(spec, dict) and spec.get('kind') == 'scientific':
        from .scientific_diagrams_render import render_scientific
        return render_scientific(spec)
    alt = validate_spec(spec)
    kind = spec['kind']
    if kind == 'pinyin':
        image = Image.new('RGB', (len(spec['syllables']) * 112, 150), 'white')
        draw = ImageDraw.Draw(image)
        for index, syllable in enumerate(spec['syllables']):
            x = index * 112
            _box(draw, (x + 2, 52, x + 110, 148), '')
            selected = _font(26)
            _require_glyphs(selected, syllable)
            if draw.textlength(syllable, font=selected) > 96:
                raise ValueError('Pinyin exceeds its readable source box')
            draw.text((x + 8, 7), syllable, font=selected, fill='black')
    elif kind == 'dialogue':
        image = Image.new('RGB', (760, 200), 'white')
        draw = ImageDraw.Draw(image)
        _box(draw, (5, 5, 365, 145), spec['left'])
        _box(draw, (395, 5, 755, 145), spec['right'])
        for x in (185, 575):
            draw.ellipse((x - 15, 155, x + 15, 180), outline='black', width=2)
            draw.line((x, 180, x, 198), fill='black', width=2)
    else:
        nodes = spec['nodes']
        columns = min(5, len(nodes))
        rows = (len(nodes) + columns - 1) // columns
        image = Image.new('RGB', (columns * 220, rows * 110), 'white')
        draw = ImageDraw.Draw(image)
        centers = {node['id']: ((index % columns) * 220 + 110, (index // columns) * 110 + 50)
            for index, node in enumerate(nodes)}
        for edge in spec['edges']:
            x1, y1 = centers[edge['from']]
            x2, y2 = centers[edge['to']]
            if y1 == y2:
                draw.line((x1, y1 + 40, x1, y1 + 49, x2, y2 + 49, x2, y2 + 40), fill='black', width=2)
            else:
                draw.line((x1, y1 + 40, x2, y2 - 40), fill='black', width=2)
            end_y = y2 + 40 if y1 == y2 else y2 - 40
            draw.polygon(((x2, end_y), (x2 - 5, end_y - 9), (x2 + 5, end_y - 9)), fill='black')
        for node in nodes:
            x, y = centers[node['id']]
            _box(draw, (x - 100, y - 40, x + 100, y + 40), node['text'])
    output = BytesIO()
    image.save(output, format='PNG')
    return output.getvalue(), alt
