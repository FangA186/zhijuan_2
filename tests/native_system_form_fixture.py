"""A real rotated-label/long-rule shape, not a blank narrow image."""
from io import BytesIO
from PIL import Image, ImageDraw
from services.diagram_public_render import _font


def form_png(width=80,height=1000,fields=('班级','姓名','学号'),*,missing=False,ambiguous=False,clockwise=False):
    image=Image.new('RGB',(height,width),'white');draw=ImageDraw.Draw(image)
    font=_font(26);baseline=round(width*.7)
    for index,field in enumerate(fields):
        start=round(index*height/len(fields)+120);end=min(height-2,start+166)
        label=field+':';box=draw.textbbox((0,0),label,font=font)
        draw.text((start-8-box[2],baseline-2-box[3]),label,font=font,fill='black')
        if not missing or index:
            draw.rectangle((start,baseline,end,baseline+1),fill='black')
        if ambiguous:draw.rectangle((start,baseline-12,end,baseline-11),fill='black')
    image=image.transpose(Image.Transpose.ROTATE_270 if clockwise else Image.Transpose.ROTATE_90)
    result=BytesIO();image.save(result,'PNG');return result.getvalue()
