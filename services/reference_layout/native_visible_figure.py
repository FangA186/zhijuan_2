"""Typeset all public ink inside the source-visible window without shrinking labels."""
from io import BytesIO
import hashlib
import math
from PIL import Image,ImageOps
from .native_graphic_renderer import native_scientific_png


def visible_scientific_png(data,spec,frame_points,top_ratio):
    if not top_ratio:return native_scientific_png(data,spec,frame_points)
    width,height=spec['width'],spec['height'];top=math.ceil(height*top_ratio)
    scale=(height-top)/height
    prepared,report=native_scientific_png(data,spec,tuple(v*scale for v in frame_points))
    body=ImageOps.contain(Image.open(BytesIO(prepared)).convert('RGBA'),(width,height-top),Image.Resampling.LANCZOS)
    result=Image.new('RGBA',(width,height),(0,0,0,0))
    result.alpha_composite(body,((width-body.width)//2,top))
    stream=BytesIO();result.save(stream,format='PNG');raw=stream.getvalue()
    report.update(source_frame_points=list(frame_points),source_visible_top_ratio=top_ratio,
        source_visible_top_pixels=top,source_window_version='native-source-image-window.v1',
        native_sha256=hashlib.sha256(raw).hexdigest())
    return raw,report
