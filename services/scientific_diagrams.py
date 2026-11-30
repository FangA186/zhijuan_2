"""Bounded public scientific primitives, never executable graphics or source images."""
import math
import unicodedata

FAMILIES = ('apparatus', 'particle_model', 'graph', 'chemical_expression', 'illustration')
FIELDS = {'line': {'points'}, 'polyline': {'points'}, 'arrow': {'points'},
          'rect': {'box'}, 'ellipse': {'box'}, 'text': {'x', 'y', 'text', 'size'}}


def number(value, low, high):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError('Scientific coordinate outside supported range')
    return value


def validate_shape(shape):
    if not isinstance(shape, dict) or set(shape) != {'family', 'panel_count', 'aspect_ratio'}:
        raise ValueError('Invalid scientific shape')
    if shape['family'] not in FAMILIES or type(shape['panel_count']) is not int or not 1 <= shape['panel_count'] <= 8:
        raise ValueError('Invalid scientific family or panels')
    number(shape['aspect_ratio'], .05, 20)
    if shape['aspect_ratio'] != round(shape['aspect_ratio'], 3):
        raise ValueError('Scientific aspect ratio requires three decimal precision')
    return shape


def validate_spec(spec):
    if not isinstance(spec, dict) or set(spec) != {'kind', 'family', 'width', 'height', 'panel_count', 'elements'}:
        raise ValueError('Invalid scientific fields')
    if spec['kind'] != 'scientific': raise ValueError('Invalid scientific kind')
    for key in ('width', 'height'):
        if type(spec[key]) is not int or not 128 <= spec[key] <= 2560:
            raise ValueError('Scientific canvas outside supported range')
    width, height = spec['width'], spec['height']
    validate_shape({'family': spec['family'], 'panel_count': spec['panel_count'],
                    'aspect_ratio': round(width / height, 3)})
    elements = spec['elements']
    if not isinstance(elements, list) or not 1 <= len(elements) <= 160:
        raise ValueError('Scientific element count outside supported range')
    labels, panels = [], set()
    for item in elements:
        if not isinstance(item, dict) or not isinstance(item.get('type'), str) or item['type'] not in FIELDS:
            raise ValueError('Unsupported scientific primitive')
        kind = item['type']
        if set(item) != {'type', 'panel'} | FIELDS[kind]: raise ValueError('Invalid scientific primitive fields')
        if type(item['panel']) is not int or not 0 <= item['panel'] < spec['panel_count']:
            raise ValueError('Invalid scientific panel')
        panels.add(item['panel'])
        if kind in ('line', 'polyline', 'arrow'):
            points = item['points']
            if not isinstance(points, list) or not (2 <= len(points) <= (40 if kind == 'polyline' else 2)):
                raise ValueError('Invalid scientific points')
            for point in points:
                if not isinstance(point, list) or len(point) != 2: raise ValueError('Invalid scientific point')
                number(point[0], 8, width-8); number(point[1], 8, height-8)
            if any(a == b for a, b in zip(points, points[1:])): raise ValueError('Zero length scientific segment')
        elif kind in ('rect', 'ellipse'):
            box = item['box']
            if not isinstance(box, list) or len(box) != 4: raise ValueError('Invalid scientific box')
            for x in (box[0], box[2]): number(x, 8, width-8)
            for y in (box[1], box[3]): number(y, 8, height-8)
            if box[2] <= box[0] or box[3] <= box[1]: raise ValueError('Empty scientific box')
        else:
            number(item['x'], 8, width-8); number(item['y'], 8, height-8)
            if type(item['size']) is not int or not 12 <= item['size'] <= 40: raise ValueError('Invalid scientific font size')
            text = item['text']
            if (not isinstance(text, str) or not text.strip() or len(text) > 64
                    or any(unicodedata.category(c).startswith('C') or c in '<>{}' for c in text)):
                raise ValueError('Invalid scientific public label')
            labels.append(text)
    if panels != set(range(spec['panel_count'])): raise ValueError('Missing scientific panel')
    alt = '公开图：科学图 ' + spec['family'] + '；' + '；'.join(labels)
    if len(alt) > 500: raise ValueError('Scientific public labels exceed alt limit')
    return alt


def canvas_for_ratio(ratio):
    """Find integer canvas dimensions that preserve the frozen three-decimal ratio."""
    number(ratio, .05, 20)
    choices = []
    for height in range(128, 2561):
        width = round(height * ratio)
        if 128 <= width <= 2560 and round(width / height, 3) == ratio:
            choices.append((abs(width*height-512*512), width, height))
    if not choices: raise ValueError('Scientific aspect ratio cannot be represented')
    _, width, height = min(choices)
    return width, height
