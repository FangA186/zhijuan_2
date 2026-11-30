"""Trusted occurrence geometry only: never crop, resize or discard private source pixels."""
import re
from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_model import own_nodes, A, R, q

WP = '{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}'
PIC = '{http://schemas.openxmlformats.org/drawingml/2006/picture}'
DRAW = '{' + A + '}'


def integer(value, minimum, maximum):
    if not isinstance(value, str) or not re.fullmatch(r'-?[0-9]{1,10}', value):
        raise ValueError('NATIVE_IMAGE_GEOMETRY_INTEGER_INVALID')
    result = int(value)
    if not minimum <= result <= maximum:
        raise ValueError('NATIVE_IMAGE_GEOMETRY_INTEGER_INVALID')
    return result


def occurrence_geometry(paragraph, blip, all_blips):
    parent = blip.getparent()
    crops = parent.findall(DRAW + 'srcRect')
    if len(crops) > 1 or len(parent.findall(DRAW + 'blip')) != 1:
        raise ValueError('NATIVE_IMAGE_CROP_AMBIGUOUS')
    crop = dict.fromkeys(('l', 't', 'r', 'b'), 0)
    if crops:
        if set(crops[0].attrib) - set(crop):
            raise ValueError('NATIVE_IMAGE_CROP_FIELDS_INVALID')
        crop.update({key: integer(value, -100000, 100000) for key, value in crops[0].attrib.items()})
    if crop['l'] + crop['r'] >= 100000 or crop['t'] + crop['b'] >= 100000:
        raise ValueError('NATIVE_IMAGE_CROP_EMPTY')
    ancestors = []
    for ancestor in blip.iterancestors():
        if ancestor is paragraph: break
        ancestors.append(ancestor)
    frames = [n for n in ancestors if n.tag in {WP + 'inline', WP + 'anchor'}]
    if len(frames) > 1:
        raise ValueError('NATIVE_IMAGE_DISPLAY_FRAME_AMBIGUOUS')
    if frames:
        frame = frames[0]
        if sum(frame in node.iterancestors() for node in all_blips) != 1:
            raise ValueError('NATIVE_IMAGE_DISPLAY_FRAME_AMBIGUOUS')
        extents = frame.findall(WP + 'extent')
    else:
        pictures = [n for n in ancestors if n.tag == PIC + 'pic']
        if len(pictures) != 1:
            raise ValueError('NATIVE_IMAGE_DISPLAY_FRAME_MISSING')
        extents = pictures[0].findall(PIC + 'spPr/' + DRAW + 'xfrm/' + DRAW + 'ext')
    if len(extents) != 1 or set(extents[0].attrib) != {'cx', 'cy'}:
        raise ValueError('NATIVE_IMAGE_DISPLAY_EXTENT_AMBIGUOUS')
    extent = {key: integer(extents[0].get(key), 1, 100000000) for key in ('cx', 'cy')}
    return {'source_crop': crop, 'display_extent_emu': extent,
            'display_aspect_ratio': round(extent['cx'] / extent['cy'], 3)}


def attach_private_image_geometry(inventory, source):
    _, paragraphs = source_tree(source)
    for row in inventory['paragraphs']:
        images = row.get('private_images') or []
        if not images: continue
        paragraph = paragraphs[row['paragraph_id']]
        blips = own_nodes(paragraph, './/a:blip')
        if len(images) != len(blips):
            raise ValueError('NATIVE_IMAGE_OCCURRENCE_GEOMETRY_MISMATCH')
        for ordinal, image in enumerate(images, 1):
            blip = blips[ordinal-1]
            if (image.get('image_ordinal') != ordinal
                    or image.get('relationship_id') != blip.get('{' + R + '}embed')):
                raise ValueError('NATIVE_IMAGE_OCCURRENCE_GEOMETRY_MISMATCH')
            image.update(occurrence_geometry(paragraph, blip, blips))
            if (image.get('intrinsic_height_px', 0) in range(30, 301)
                    and image.get('intrinsic_width_px', 0) >= 160
                    and image['intrinsic_width_px']/image['intrinsic_height_px'] >= 2.8):
                from services.reference_layout.native_image_groups import group_parts
                try:
                    tiles = group_parts(source, paragraph, image['relationship_id'],
                        [f'choice-owner/option/{letter}/0' for letter in 'ABCD'])
                    image['source_option_atlas'] = [{k:t[k] for k in
                        ('label','aspect_ratio','frame_points','caption_top_ratio')} for t in tiles]
                except ValueError:
                    pass  # No atlas proof; preserve the complete original image and normal guards.
    return inventory


def validate_display_shapes(source, bindings, semantics):
    """Scientific public shape is mechanically bound to this occurrence's displayed frame."""
    _, paragraphs = source_tree(source)
    for entry in bindings:
        for rid, selector in entry.get('images', {}).items():
            if isinstance(selector, list):
                from services.reference_layout.native_image_groups import group_parts
                tiles = group_parts(source, paragraphs[entry['paragraph_id']], rid, selector)
                for tile in tiles:
                    shape = (semantics.get(tile['selector']) or {}).get('diagram_shape') or {}
                    if shape.get('aspect_ratio') != tile['aspect_ratio'] or shape.get('panel_count') != 1:
                        proven = ' '.join(f"{t['selector']}={t['aspect_ratio']}" for t in tiles)
                        raise ValueError('NATIVE_OPTION_GROUP_SHAPE_CHANGED '
                            f"{tile['selector']} declared={shape.get('aspect_ratio')} "
                            f"panel_count={shape.get('panel_count')}; copy proven per-tile values exactly: {proven}")
                continue
            semantic = semantics.get(selector) or {}
            if semantic.get('diagram_kind') != 'scientific': continue
            paragraph = paragraphs[entry['paragraph_id']]
            blips = own_nodes(paragraph, './/a:blip')
            candidates = [node for node in blips if node.get('{' + R + '}embed') == rid]
            if len(candidates) != 1:
                raise ValueError('NATIVE_SCIENTIFIC_OCCURRENCE_AMBIGUOUS')
            geometry = occurrence_geometry(paragraph, candidates[0], blips)
            if (semantic.get('diagram_shape') or {}).get('aspect_ratio') != geometry['display_aspect_ratio']:
                raise ValueError('NATIVE_SCIENTIFIC_DISPLAY_RATIO_CHANGED')
