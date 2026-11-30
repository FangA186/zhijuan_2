"""Deterministic new figures; preserve original image extents, never old content."""
import io
import re

from PIL import Image, ImageDraw, ImageFont

FONT = '/System/Library/Fonts/Supplemental/Songti.ttc'
LATIN = '/System/Library/Fonts/Supplemental/Arial.ttf'
SCALE = 3


def canvas(width, height):
    image = Image.new('RGB', (width*SCALE, height*SCALE), 'white')
    return image, ImageDraw.Draw(image)


def font(size, latin=False):
    return ImageFont.truetype(LATIN if latin else FONT, round(size*SCALE))


def line(draw, points, width=1, fill='black'):
    draw.line([(round(x*SCALE), round(y*SCALE)) for x,y in points], fill=fill, width=max(1,round(width*SCALE)))


def box(draw, coordinates, width=1):
    draw.rectangle(tuple(round(v*SCALE) for v in coordinates), outline='black', width=round(width*SCALE))


def centered(draw, value, coordinates, size=18, latin=False):
    x0,y0,x1,y1 = coordinates
    selected = font(size, latin)
    maximum = x1-x0-4
    lines, current = [], ''
    for character in value:
        if draw.textlength(current+character, font=selected) > maximum*SCALE and current:
            lines.append(current)
            current = character
        else:
            current += character
    if current:
        lines.append(current)
    step = size+2
    if len(lines)*step > y1-y0:
        raise ValueError('New figure text overflows its original image box')
    for index, value in enumerate(lines):
        width = draw.textlength(value, font=selected)/SCALE
        draw.text(((x0+x1-width)/2*SCALE, (y0+(y1-y0-len(lines)*step)/2+index*step)*SCALE),
                  value, font=selected, fill='black')


def png(image):
    output = io.BytesIO()
    image.save(output, format='PNG')
    return output.getvalue()


def pinyin(syllables, width):
    image, draw = canvas(width, 160)
    count, cell = len(syllables), width/len(syllables)
    for index, syllable in enumerate(syllables):
        if re.search(r'[\u4e00-\u9fff]', syllable):
            raise ValueError('Student pinyin figures cannot contain target Chinese answers')
        left, right = index*cell, (index+1)*cell
        centered(draw, syllable, (left, 0, right, 48), 30, True)
        box(draw, (left+1, 50, right-1, 158), 1.6)
        for x in range(0, 108, 10):
            line(draw, [(left+cell/2, 50+x), (left+cell/2, 55+x)], .8, '#888888')
        for x in range(int(left), int(right)-5, 10):
            line(draw, [(x+2,104),(min(x+7,right-2),104)], .8, '#888888')
    return png(image)


def mind_map(data):
    image, draw = canvas(717, 131)
    starts, widths = [1,115,230,345,460], [90,90,90,90,255]
    for index, (left,width) in enumerate(zip(starts,widths)):
        right, center = left+width, left+width/2
        box(draw,(left,8,right,55))
        box(draw,(left,86,right,129))
        centered(draw,data['upper'][index],(left,9,right,54),16)
        centered(draw,data['lower'][index],(left,87,right,128),16)
        line(draw,[(center,56),(center,82)])
        line(draw,[(center-4,76),(center,82),(center+4,76)])
        if index<4:
            line(draw,[(right+4,31),(starts[index+1]-4,31)])
    return png(image)


def dialogue(data):
    image, draw = canvas(543,142)
    box(draw,(2,48,208,129))
    box(draw,(316,6,540,83))
    centered(draw,data['left'],(6,51,204,125),16)
    centered(draw,data['right'],(320,9,536,79),16)
    line(draw,[(209,82),(222,87),(211,94)])
    line(draw,[(315,50),(304,60),(315,66)])
    for x,y,height in [(250,48,66),(287,25,92)]:
        radius=8
        draw.ellipse(tuple(round(v*SCALE) for v in (x-radius,y-radius,x+radius,y+radius)),outline='black',width=2*SCALE)
        line(draw,[(x,y+8),(x,y+height*.65)],2)
        line(draw,[(x-15,y+30),(x,y+19),(x+14,y+32)],2)
        line(draw,[(x,y+height*.65),(x-10,135)],2)
        line(draw,[(x,y+height*.65),(x+10,135)],2)
    return png(image)


def generate(assets):
    outputs = {}
    for index, width in enumerate([227,227,339,227],1):
        outputs[f'rId{index+11}'] = pinyin(assets['pinyin'][f'pinyin_{index}'],width)
    outputs['rId16'] = mind_map(assets['mind_map'])
    outputs['rId17'] = dialogue(assets['dialogue'])
    return outputs
