"""Physical-label constraints and cached native figure fit; no source image content."""
from functools import lru_cache
import json
import math
from services import diagram_assets
from services.reference_layout.native_graphic_renderer import native_scientific_png, MIN_POINTS, VERSION


def display_facts(item):
    if 'native_display_frame_points' not in item: return {}
    frame = item['native_display_frame_points']
    if (item.get('type') != 'asset' or not isinstance(frame,list) or len(frame)!=2
            or any(type(v) not in (int,float) or not math.isfinite(v) or not .1<=v<=8000 for v in frame)):
        raise ValueError('NATIVE_DISPLAY_FRAME_INVALID')
    capacity = max(1,min(500,int(frame[0]/(MIN_POINTS*.6))*max(1,int(frame[1]/(MIN_POINTS*.9)))))
    return {'native_display_frame_points':list(frame),'minimum_label_points':MIN_POINTS,
            'recommended_total_label_characters':capacity,
            'prefer_unlabelled_shapes':frame[0]<40 and (item.get('diagram_shape') or {}).get('family')=='particle_model'}


@lru_cache(maxsize=1024)
def _fit(asset_id, alt, width, height, version, asset_root):
    try:
        if str(diagram_assets.ASSET_DIR.resolve()) != asset_root: raise ValueError('NATIVE_GRAPHIC_ASSET_ROOT_CHANGED')
        data=diagram_assets.load_native_diagram_png(asset_id,alt)
        metadata=json.loads((diagram_assets.ASSET_DIR/(asset_id+'.json')).read_text())
        if metadata['spec'].get('kind')!='scientific': return None
        native_scientific_png(data,metadata['spec'],(width,height))
        return None
    except (OSError,KeyError,TypeError,ValueError) as exc:
        text=str(exc)
        return text if text.startswith('NATIVE_GRAPHIC_') and text.replace('_','').isalnum() else 'NATIVE_GRAPHIC_READABILITY_UNPROVEN'


def figure_failure(block, requirement):
    if 'native_display_frame_points' not in requirement: return None
    frame=display_facts(requirement)['native_display_frame_points']
    if not diagram_assets.diagram_asset_matches(block['asset_id'], block['alt']): return 'NATIVE_GRAPHIC_ASSET_INTEGRITY'
    if block['alt'].startswith('算筹纵式记数：'): return 'NATIVE_GRAPHIC_KIND_MISMATCH_EXPECTED_SCIENTIFIC'
    try:
        spec=json.loads((diagram_assets.ASSET_DIR/(block['asset_id']+'.json')).read_text())['spec']
        if spec.get('kind') != requirement['diagram_kind']: return 'NATIVE_GRAPHIC_KIND_MISMATCH'
        if spec.get('kind') == 'scientific' and spec.get('family') != requirement['diagram_shape']['family']:
            return 'NATIVE_GRAPHIC_FAMILY_MISMATCH'
    except (OSError,KeyError,TypeError,ValueError): return 'NATIVE_GRAPHIC_METADATA_UNPROVEN'
    return _fit(block['asset_id'],block['alt'],frame[0],frame[1],VERSION,str(diagram_assets.ASSET_DIR.resolve()))
