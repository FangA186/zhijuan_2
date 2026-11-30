"""Prove every non-text mark is a regular slash hatch or binding dash."""
from .native_margin_pixels import image_ink,components,box,recognize_vertical

LABEL='装订线内不准答题'


def prove_hatched_margin(raw):
    image,ink=image_ink(raw);w,h=image.size
    long=[x for x in range(w) if sum((x,y) in ink for y in range(h))>h*.35]
    if not long or long!=list(range(min(long),max(long)+1)) or len(long)>w*.02:
        raise ValueError('NATIVE_MARGIN_DASH_UNPROVEN')
    line_x=sum(long)/len(long);left=line_x<w*.2;right=line_x>w*.8
    if not left and not right:raise ValueError('NATIVE_MARGIN_DASH_POSITION')
    rest=ink-{(x,y) for x in long for y in range(h)}
    slashes=[];patterns=[]
    for pts in components(rest):
        x0,y0,x1,y1=box(pts);bw,bh=x1-x0,y1-y0
        if not .04*w<=bw<=.09*w or not .007*h<=bh<=.02*h:continue
        if all(abs((x-x0)/(bw-1)+(y-y0)/(bh-1)-1)<=.12 for x,y in pts):
            slashes.append((x0,y0,x1,y1));patterns.append(pts)
    if len(slashes)<100:raise ValueError('NATIVE_MARGIN_HATCH_COUNT')
    xs=sorted({b[0] for b in slashes});ys=sorted({b[1] for b in slashes})
    if not 4<=len(xs)<=20 or not 20<=len(ys)<=120:raise ValueError('NATIVE_MARGIN_HATCH_GRID')
    if max(b-a for a,b in zip(xs,xs[1:]))-min(b-a for a,b in zip(xs,xs[1:]))>1:raise ValueError('NATIVE_MARGIN_HATCH_COLUMNS')
    if len({b-a for a,b in zip(ys,ys[1:])})!=1:raise ValueError('NATIVE_MARGIN_HATCH_ROWS')
    if len(slashes)<len(xs)*len(ys)*.95:raise ValueError('NATIVE_MARGIN_HATCH_INCOMPLETE')
    sample=max(patterns,key=len);sx,sy,_,_=box(sample);shape={(x-sx,y-sy) for x,y in sample}
    all_pattern={(x+dx,y+dy) for x in xs for y in ys for dx,dy in shape}
    glyphs=rest-all_pattern
    if any(not (x>w*.85 if left else x<w*.12) or not h*.3<y<h*.65 for x,y in glyphs):
        raise ValueError('NATIVE_MARGIN_UNKNOWN_INK')
    glyph_boxes=recognize_vertical(image,glyphs,LABEL)
    return {'kind':'public_hatched_binding','width_px':w,'height_px':h,'label':LABEL,
        'label_boxes':glyph_boxes,'line_x':line_x,'dash_boxes':[box(p) for p in components(ink-rest)],
        'hatch_boxes':[[x,y,x+max(b[2]-b[0] for b in slashes),y+max(b[3]-b[1] for b in slashes)] for x in xs for y in ys]}
