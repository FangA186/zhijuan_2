"""Locate source option captions and white gutters without changing source pixels."""
from io import BytesIO
import hashlib
from PIL import Image



def _ocr_caption(image, recognize):
    width,height=image.size;top=int(height*.8);strip=image.crop((0,top,width,height));observations=[]
    for scale in (4,6):
        enlarged=strip.resize((width*scale,(height-top)*scale));buf=BytesIO();enlarged.save(buf,format='PNG')
        rows=recognize(buf.getvalue())['orientations'][0]['text']
        if len(rows)!=4 or any(row['text'].strip() not in 'ABCDabcd' or len(row['text'].strip())!=1 for row in rows):return None
        rows=sorted(rows,key=lambda row:row['bbox'][0]);labels=[row['text'].strip() for row in rows]
        if labels not in [list('ABCD'),list('abcd')]:return None
        centers=[(row['bbox'][0]+row['bbox'][2]/2)*width for row in rows]
        if any(b-a<width*.15 for a,b in zip(centers,centers[1:])):return None
        observations.append((labels,centers))
    if observations[0][0]!=observations[1][0] or any(abs(a-b)>2 for a,b in zip(observations[0][1],observations[1][1])):return None
    return {'labels':observations[0][0],'centers':observations[0][1],
            'caption_top_ratio':top/height,'method':'two-scale-ocr-v1'}


def caption_cuts(raw, recognize):
    image=Image.open(BytesIO(raw)).convert('RGB');width,height=image.size
    if width<160 or height<30 or not 2.8<=width/height<=10:return None
    from .native_option_glyphs import recognize_caption
    caption=recognize_caption(image) or _ocr_caption(image,recognize)
    if not caption:return None
    pixels=image.load();white=[x for x in range(width) if all(min(pixels[x,y])>=245 for y in range(height))]
    cuts=[0]
    for a,b in zip(caption['centers'],caption['centers'][1:]):
        candidates=[x for x in white if a+width*.05<x<b-width*.05 and x-1 in white and x+1 in white]
        if not candidates:return None
        cuts.append(min(candidates,key=lambda x:abs(x-(a+b)/2)))
    cuts.append(width)
    return {**caption,'cuts_px':cuts,'image_size_px':[width,height],
            'source_image_sha256':hashlib.sha256(raw).hexdigest()}

