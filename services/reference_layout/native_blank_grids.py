"""Prove empty orthogonal writing grids and redraw only their line geometry."""
from io import BytesIO
from functools import lru_cache
from PIL import Image,ImageDraw
from .native_margin_pixels import bands


@lru_cache(maxsize=16)
def prove_blank_grid(raw):
    im=Image.open(BytesIO(raw)).convert('L');w,h=im.size
    if not 50<=w<=2000 or not 50<=h<=1000:return None
    points={(x,y) for y in range(h) for x in range(w) if im.getpixel((x,y))<220}
    hs=bands(y for y in range(h) if sum((x,y) in points for x in range(w))>w*.25)
    vs=bands(x for x in range(w) if sum((x,y) in points for y in range(h))>h*.25)
    if len(hs) not in {3,4} or not 2<=len(vs)<=9:return None
    if any(len(b)>4 for b in hs+vs):return None
    ys=[sum(b)/len(b) for b in hs];xs=[sum(b)/len(b) for b in vs]
    if max(b-a for a,b in zip(ys,ys[1:]))-min(b-a for a,b in zip(ys,ys[1:]))>2:return None
    if max(b-a for a,b in zip(xs,xs[1:]))-min(b-a for a,b in zip(xs,xs[1:]))>2:return None
    if any(all(abs(y-v)>2 for v in ys) and all(abs(x-v)>2 for v in xs) for x,y in points):return None
    kind='hanzi' if len(hs)==len(vs)==3 and abs(w/h-1)<.02 else 'pinyin' if len(hs)==4 and w/h>3 else None
    if kind is None:return None
    lines=[]
    for axis,groups in [('h',hs),('v',vs)]:
        for band in groups:
            at=round(sum(band)/len(band));length=w if axis=='h' else h
            values=[i for i in range(length) if ((i,at) if axis=='h' else (at,i)) in points]
            segments=[[b[0],b[-1]] for b in bands(values)]
            lines.append({'axis':axis,'at':at,'width':len(band),'segments':segments,
                'gray':min(im.getpixel((i,at) if axis=='h' else (at,i)) for i in values)})
    return {'kind':kind,'columns':1 if kind=='hanzi' else len(vs)-1,'width_px':w,'height_px':h,'lines':lines}


def render_blank_grid(proof):
    im=Image.new('RGB',(proof['width_px'],proof['height_px']),'white');draw=ImageDraw.Draw(im)
    for line in proof['lines']:
        for start,end in line['segments']:
            p=(start,line['at'],end,line['at']) if line['axis']=='h' else (line['at'],start,line['at'],end)
            draw.line(p,fill=(line['gray'],)*3,width=line['width'])
    out=BytesIO();im.save(out,'PNG');return out.getvalue()


def hanzi_grid_spec():
    return {'kind':'scientific','family':'illustration','width':512,'height':512,'panel_count':1,
        'elements':[{'type':'line','panel':0,'points':points} for points in
                    [[[8,y],[504,y]] for y in (8,256,504)]+[[[x,8],[x,504]] for x in (8,256,504)]]}
