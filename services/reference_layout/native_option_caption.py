"""Fresh structural option letters beneath generated figures; no source pixels."""
from io import BytesIO
import math
from PIL import Image, ImageOps
from .native_graphic_text import measure_label, label_mask


def add_option_caption(data, label, caption_top_ratio, frame_points, *, visible_top_ratio=0):
    if label not in 'ABCDabcd' or len(label)!=1 or not .65<=caption_top_ratio<=.9:
        raise ValueError('NATIVE_OPTION_CAPTION_PROOF_INVALID')
    image=Image.open(BytesIO(data)).convert('RGBA');width,height=image.size
    top=round(height*caption_top_ratio)
    visible=math.ceil(height*visible_top_ratio)
    if visible<0 or visible>=top-2:raise ValueError('NATIVE_OPTION_VISIBLE_WINDOW_INVALID')
    output=Image.new('RGBA',image.size,(0,0,0,0))
    body=ImageOps.contain(image,(width,top-visible-2),Image.Resampling.LANCZOS)
    output.alpha_composite(body,((width-body.width)//2,visible+(top-visible-body.height)//2))
    font_size=math.ceil(6*height/frame_points[1])
    layout=measure_label(label,font_size,width)
    mask=label_mask(image.size,layout,(width/2,(top+height)/2),(0,top,width,height))
    output.alpha_composite(Image.composite(Image.new('RGBA',image.size,(0,0,0,255)),
                                          Image.new('RGBA',image.size),mask))
    buf=BytesIO();output.save(buf,format='PNG')
    return buf.getvalue()
