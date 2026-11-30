"""Finite blank identity boxes, decorative triangles and the public binding notice."""
from io import BytesIO
from PIL import Image
from .native_margin_pixels import components,box,bands,recognize_vertical

NOTICE='考生须将试卷按要求填写，不得在装订线内答题。'
FIELDS=('考点','考场','考号','姓名')


def prove_identity_margin(raw):
    image=Image.open(BytesIO(raw)).convert('RGB');w,h=image.size
    if not 100<=w<=800 or not 500<=h<=4000 or not .1<=w/h<=.3:raise ValueError('NATIVE_MARGIN_IMAGE_DIMENSIONS')
    ink={(x,y) for y in range(h) for x in range(w) if min(image.getpixel((x,y)))<220}
    long=[x for x in range(w) if sum((x,y) in ink for y in range(h))>h*.35]
    if not long or min(long)<w*.8 or len(long)>w*.02:raise ValueError('NATIVE_MARGIN_IDENTITY_DASH')
    line_x=sum(long)/len(long);dash={(x,y) for x,y in ink if x in long};rest=ink-dash
    horizontal=bands(y for y in range(h) if sum((x,y) in rest for x in range(int(line_x-w*.05)))>w*.6)
    if len(horizontal)!=12:raise ValueError('NATIVE_MARGIN_IDENTITY_BOXES')
    forms=[];taken=set()
    for index in range(4):
        top,middle,bottom=horizontal[index*3:index*3+3]
        xs=[x for x,y in rest if y==top[0] and x<line_x-w*.05]
        x0,x1=min(xs),max(xs);y0,y1=top[0],bottom[-1];divider=middle[0]
        region={(x,y) for x,y in rest if x0<=x<=x1 and y0<=y<=y1}
        allowed=lambda x,y:abs(x-x0)<=1 or abs(x-x1)<=1 or min(abs(y-y0),abs(y-divider),abs(y-y1))<=1
        inner={(x,y) for x,y in region if not allowed(x,y)}
        if not inner or any(y>=divider-1 for x,y in inner):raise ValueError('NATIVE_MARGIN_IDENTITY_FILLED')
        gx0,gy0,gx1,gy1=box(inner)
        crop=image.crop((gx0-3,gy0-3,gx1+3,gy1+3));crop=crop.resize((crop.width*3,crop.height*3))
        buf=BytesIO();crop.save(buf,'PNG')
        from .image_vision import _run
        result=_run(buf.getvalue(),30,single_orientation=True);views=result.get('orientations',[])
        if len(views)!=1 or views[0].get('rotation')!=0:raise ValueError('NATIVE_MARGIN_IDENTITY_OCR')
        text=''.join(''.join(r.get('text','').split()) for r in views[0].get('text',[]))
        if text!=FIELDS[index]:raise ValueError('NATIVE_MARGIN_IDENTITY_LABEL:'+text)
        glyph_columns=bands(x for x,y in inner)
        if len(glyph_columns)!=len(text):raise ValueError('NATIVE_MARGIN_IDENTITY_GLYPHS')
        forms.append({'bbox':[x0,y0,x1+1,y1+1],'divider_y':divider,'label':text,
            'label_boxes':[box({p for p in inner if cols[0]<=p[0]<=cols[-1]}) for cols in glyph_columns]})
        taken|=region
    remaining=rest-taken
    triangles=[];glyphs=set()
    for pts in components(remaining):
        x0,y0,x1,y1=box(pts);bw,bh=x1-x0,y1-y0
        if x0>w*.8:glyphs|=pts;continue
        if not .03*w<=bw<=.08*w or not .005*h<=bh<=.015*h:raise ValueError('NATIVE_MARGIN_TRIANGLE_SHAPE')
        if any(min(abs((y-y0)/(bh-1)-2*abs((x-x0)/(bw-1)-.5)),abs((y-y0)/(bh-1)-1))>.15 for x,y in pts):
            raise ValueError('NATIVE_MARGIN_TRIANGLE_INK')
        triangles.append([x0,y0,x1,y1])
    if not 40<=len(triangles)<=600:raise ValueError('NATIVE_MARGIN_TRIANGLE_COUNT')
    sizes={(b[2]-b[0],b[3]-b[1]) for b in triangles}
    if len(sizes)!=1:raise ValueError('NATIVE_MARGIN_TRIANGLE_INCONSISTENT')
    glyph_boxes=recognize_vertical(image,glyphs,NOTICE)
    return {'kind':'public_identity_binding','width_px':w,'height_px':h,'label':NOTICE,
        'label_boxes':glyph_boxes,'line_x':line_x,'dash_boxes':[box(p) for p in components(dash)],
        'identity_boxes':forms,'triangle_boxes':triangles}
