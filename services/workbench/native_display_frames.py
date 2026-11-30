"""Source-proven physical image sizes, projected as answer-free author constraints."""
from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_model import own_nodes, R
from services.reference_layout.native_semantics_projection import projection
from .native_private_image_geometry import occurrence_geometry


def display_frame_map(native, source):
    _, paragraphs = source_tree(source)
    projected = projection(native); result = {}
    for entry in native['manifest']['entries']:
        node = paragraphs[entry['paragraph_id']]; blips = own_nodes(node, './/a:blip')
        for rid, selector in entry['images'].items():
            if isinstance(selector, list):
                from services.reference_layout.native_image_groups import group_parts
                for tile in group_parts(source, node, rid, selector):
                    result[projected[tile['selector']]] = [round(x,3) for x in tile['frame_points']]
                continue
            if selector.startswith('context/') or (native.get('asset_semantics', {}).get(selector) or {}).get('diagram_kind') != 'scientific': continue
            candidates = [b for b in blips if b.get('{'+R+'}embed') == rid]
            if len(candidates) != 1: raise ValueError('NATIVE_DISPLAY_FRAME_AMBIGUOUS')
            extent = occurrence_geometry(node,candidates[0],blips)['display_extent_emu']
            result[projected[selector]] = [round(extent['cx']/12700,3),round(extent['cy']/12700,3)]
    return result


def attach_display_frames(slot, frames):
    key = slot.get('material_group_id') if slot.get('kind') == 'material_group' else slot.get('template_slot_id')
    for item in slot.get('native_content_requirements', []):
        if item['type'] == 'asset' and (key,item['component_path']) in frames:
            item['native_display_frame_points'] = list(frames[key,item['component_path']])
    for child in slot.get('child_slots', []): attach_display_frames(child,frames)
    return slot
