"""Regenerate proved public geometry and canonical labels; never copy source pixels."""
from io import BytesIO
from PIL import Image,ImageDraw,ImageFont


def _label(image,text,bounds,*,bold=False):
    x0,y0,x1,y1=bounds;size=max(8,(y1-y0)*3)
    font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Songti.ttc',size,index=1 if bold else 6)
    box=font.getbbox(text);tile=Image.new('RGB',(box[2]-box[0]+4,box[3]-box[1]+4),'white')
    ImageDraw.Draw(tile).text((2-box[0],2-box[1]),text,font=font,fill='black')
    tile=tile.resize((x1-x0,y1-y0),Image.Resampling.LANCZOS);image.paste(tile,(x0,y0))


def render_public_margin(proof):
    width,height=proof['width_px'],proof['height_px']
    image=Image.new('RGB',(width,height),'white');draw=ImageDraw.Draw(image)
    for b in proof['dash_boxes']:draw.rectangle((b[0],b[1],b[2]-1,b[3]-1),fill='#555555')
    for x0,y0,x1,y1 in proof.get('hatch_boxes',[]):draw.line((x0,y1-1,x1-1,y0),fill='#555555',width=1)
    for x0,y0,x1,y1 in proof.get('triangle_boxes',[]):
        draw.line(((x0+x1-1)/2,y0,x1-1,y1-1,x0,y1-1,(x0+x1-1)/2,y0),fill='#777777',width=1)
    for form in proof.get('identity_boxes',[]):
        x0,y0,x1,y1=form['bbox'];draw.rectangle((x0,y0,x1-1,y1-1),outline='black',width=2)
        draw.line((x0,form['divider_y'],x1-1,form['divider_y']),fill='black',width=2)
        for char,b in zip(form['label'],form['label_boxes'],strict=True):_label(image,char,b,bold=True)
    for char,b in zip(proof['label'],proof['label_boxes'],strict=True):
        if proof['kind']=='public_hatched_binding':draw.rectangle((b[0]-1,b[1]-1,b[2]+1,b[3]+1),fill='white')
        _label(image,char,b,bold=proof['kind']=='public_hatched_binding')
    out=BytesIO();image.save(out,'PNG');return out.getvalue()
