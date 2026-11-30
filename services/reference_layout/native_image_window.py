"""Reserve the source's exact-line baseline offset inside an unchanged image frame."""
import math
from .native_model import NS,own_nodes,q,R


def visible_top_ratio(paragraph, rid, frame_points):
    spacing=paragraph.find('w:pPr/w:spacing',NS)
    if spacing is None or spacing.get(q('lineRule'))!='exact':
        return 0.
    blips=[b for b in own_nodes(paragraph,'.//a:blip') if b.get('{'+R+'}embed')==rid]
    if len(blips)!=1:raise ValueError('NATIVE_IMAGE_WINDOW_OCCURRENCE_AMBIGUOUS')
    run=next((p for p in blips[0].iterancestors() if p.tag==q('r')),None)
    position=run.find('w:rPr/w:position',NS) if run is not None else None
    if position is None:return 0.
    shift=int(position.get(q('val')))/2
    if shift>=0:return 0.
    height=frame_points[1];line=int(spacing.get(q('line')))/20
    reserve=max(0,height-line)-shift+1  # One point protects boundary antialiasing.
    if not math.isfinite(height) or height<=0 or reserve/height>.45:
        raise ValueError('NATIVE_IMAGE_WINDOW_UNSUPPORTED')
    return reserve/height
