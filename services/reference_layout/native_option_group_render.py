"""Compose four fresh public options inside the original single image frame."""
from io import BytesIO
import hashlib
import json
import math
from PIL import Image, ImageOps
from services import diagram_assets
from .native_image_groups import group_parts
from .native_graphic_renderer import native_scientific_png
from .native_option_caption import add_option_caption


def render_option_group(source, paragraph, rid, selectors, consume, resolve):
    tiles=group_parts(source,paragraph,rid,selectors)
    fw=sum(t['frame_points'][0] for t in tiles);fh=tiles[0]['frame_points'][1]
    width,height=max(1,round(fw*4)),max(1,round(fh*4))
    from .native_image_window import visible_top_ratio
    visible=visible_top_ratio(paragraph,rid,(fw,fh))
    if width*height>40_000_000:raise ValueError('NATIVE_IMAGE_CAPACITY_EXCEEDED')
    output=Image.new('RGBA',(width,height),(0,0,0,0))
    for tile in tiles:
        block=consume(tile['selector'],'asset');data=resolve(block['asset_id'],block['alt'])
        if hashlib.sha256(data).hexdigest()!=block['asset_id']:raise ValueError('NATIVE_OPTION_ASSET_CHANGED')
        metadata=json.loads((diagram_assets.ASSET_DIR/(block['asset_id']+'.json')).read_text())
        spec=metadata['spec']
        if spec.get('kind')!='scientific' or spec.get('panel_count')!=1:
            raise ValueError('NATIVE_OPTION_GROUP_PUBLIC_SHAPE_INVALID')
        # Caption composition scales the entire plot into the source's upper band.
        # Measure label points in that final displayed area, not the full tile.
        body_scale=(round(spec['height']*tile['caption_top_ratio'])-math.ceil(spec['height']*visible)-2)/spec['height']
        if body_scale<=0:raise ValueError('NATIVE_OPTION_VISIBLE_WINDOW_INVALID')
        body_frame=tuple(points*body_scale for points in tile['frame_points'])
        rendered,_=native_scientific_png(data,spec,body_frame)
        rendered=add_option_caption(rendered,tile['label'],tile['caption_top_ratio'],tile['frame_points'],visible_top_ratio=visible)
        image=Image.open(BytesIO(rendered)).convert('RGBA')
        left,right=round(width*tile['left_ratio']),round(width*tile['right_ratio'])
        fitted=ImageOps.contain(image,(right-left,height),Image.Resampling.LANCZOS)
        output.alpha_composite(fitted,(left+(right-left-fitted.width)//2,(height-fitted.height)//2))
    buf=BytesIO();output.save(buf,format='PNG');return buf.getvalue()
