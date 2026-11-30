"""Pixel geometry helpers for finite, regenerated public binding strips."""
from io import BytesIO
from PIL import Image


def image_ink(raw):
    image=Image.open(BytesIO(raw)).convert('RGB');w,h=image.size
    if not 100<=w<=800 or not 500<=h<=4000 or not .1<=w/h<=.3:
        raise ValueError('NATIVE_MARGIN_IMAGE_DIMENSIONS')
    return image,{(x,y) for y in range(h) for x in range(w) if min(image.getpixel((x,y)))<128}


def components(points):
    points=set(points);out=[]
    while points:
        seed=points.pop();todo=[seed];group={seed}
        while todo:
            x,y=todo.pop()
            for dx,dy in ((-1,-1),(0,-1),(1,-1),(-1,0),(1,0),(-1,1),(0,1),(1,1)):
                item=(x+dx,y+dy)
                if item in points:points.remove(item);todo.append(item);group.add(item)
        out.append(group)
    return out


def box(points):
    return [min(x for x,y in points),min(y for x,y in points),max(x for x,y in points)+1,max(y for x,y in points)+1]


def bands(values):
    out=[]
    for v in sorted(set(values)):
        if not out or v>out[-1][-1]+1:out.append([v])
        else:out[-1].append(v)
    return out


def recognize_vertical(image,points,expected):
    rows=bands(y for x,y in points)
    if len(rows)!=len(expected):raise ValueError('NATIVE_MARGIN_LABEL_GLYPHS')
    boxes=[box({p for p in points if row[0]<=p[1]<=row[-1]}) for row in rows]
    cell=max(max(b[2]-b[0],b[3]-b[1]) for b in boxes)*3
    target=Image.new('RGB',(cell*len(boxes),cell+10),'white')
    for i,b in enumerate(boxes):
        cropped=image.crop((b[0]-2,b[1]-2,b[2]+2,b[3]+2));cropped=cropped.resize((cropped.width*2,cropped.height*2))
        target.paste(cropped,(i*cell+5,5))
    output=BytesIO();target.save(output,'PNG')
    from .image_vision import _run
    result=_run(output.getvalue(),30,single_orientation=True)
    views=result.get('orientations',[])
    if len(views)!=1 or views[0].get('rotation')!=0:raise ValueError('NATIVE_MARGIN_LABEL_OCR')
    text=''.join(''.join(row.get('text','').split()) for row in views[0].get('text',[]))
    if text.translate(str.maketrans({'訂':'订','線':'线','內':'内','準':'准','題':'题','’':'，',',':'，'}))!=expected:
        raise ValueError('NATIVE_MARGIN_LABEL_TEXT:'+text)
    return boxes
