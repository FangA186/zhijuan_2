"""Conservative small-caption recognition when line OCR misses isolated letters.

This is a source candidate only: physical gutter/whole-page equivalence and full
choice binding checks remain mandatory. Ambiguous, non-ABCD and missing-font
results are rejected, not filled by expected sequence.
"""
from functools import lru_cache
from pathlib import Path
import os
import shutil
from PIL import Image, ImageChops, ImageDraw, ImageFont


def components(image):
    gray=image.convert('L');width,height=image.size
    points={(x,y) for y in range(int(height*.78),height) for x in range(width) if gray.getpixel((x,y))<128}
    boxes=[]
    while points:
        seed=points.pop();todo=[seed];group=[seed]
        while todo:
            x,y=todo.pop()
            for dx in (-1,0,1):
                for dy in (-1,0,1):
                    point=(x+dx,y+dy)
                    if point in points:points.remove(point);todo.append(point);group.append(point)
        box=(min(x for x,y in group),min(y for x,y in group),max(x for x,y in group)+1,max(y for x,y in group)+1)
        if 3<=box[3]-box[1]<=height*.2 and 2<=box[2]-box[0]<=width*.06 and box[1]>height*.8:boxes.append(box)
    return sorted(boxes)


def holes(image):
    gray=image.convert('L');w,h=image.size
    points={(x,y) for x in range(w) for y in range(h) if gray.getpixel((x,y))>=128};count=0
    while points:
        seed=points.pop();todo=[seed];group=[seed]
        while todo:
            x,y=todo.pop()
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                p=(x+dx,y+dy)
                if p in points:points.remove(p);todo.append(p);group.append(p)
        if all(0<x<w-1 and 0<y<h-1 for x,y in group):count+=1
    return count


def font_paths():
    # 试卷正文选项标签常用衬线体；Charter 覆盖题图导出的中粗衬线标签。仅补字体库，不放宽打分与拓扑门槛。
    paths=['/System/Library/Fonts/Supplemental/Arial Bold.ttf','/System/Library/Fonts/Supplemental/Arial.ttf',
           '/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf','/System/Library/Fonts/Supplemental/Times New Roman.ttf',
           '/System/Library/Fonts/Supplemental/Charter.ttc',
           '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
           '/usr/share/fonts/truetype/msttcorefonts/Times_New_Roman.ttf']
    office=os.getenv('ZHIJUAN_SOFFICE_PATH') or shutil.which('soffice')
    if office:
        paths.append(str(Path(office).resolve().parent.parent/'Resources/fonts/truetype/DejaVuSans-Bold.ttf'))
    return tuple(path for path in paths if Path(path).is_file())


@lru_cache(maxsize=4)
def templates(paths):
    result=[]
    for char in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789':
        masks=[]
        for path in paths:
            for size in range(7,25):
                font=ImageFont.truetype(path,size);box=font.getbbox(char)
                mask=Image.new('L',(box[2]-box[0],box[3]-box[1]))
                ImageDraw.Draw(mask).text((-box[0],-box[1]),char,font=font,fill=255)
                masks.append(mask.resize((32,40)).point(lambda x:255 if x>=128 else 0))
        result.append((char,masks))
    return result


def recognize_caption(image):
    boxes=components(image)
    if len(boxes)!=4 or max(b[1] for b in boxes)-min(b[1] for b in boxes)>2:return None
    labels=[];scores=[]
    for box in boxes:
        target=ImageChops.invert(image.crop(box).convert('L')).resize((32,40)).point(lambda x:255 if x>=128 else 0)
        ranking=[]
        for char,masks in templates(font_paths()):
            score=max((ImageChops.darker(target,m).histogram()[255]/max(1,ImageChops.lighter(target,m).histogram()[255]) for m in masks),default=0)
            ranking.append((score,char))
        ranking.sort(reverse=True)
        strong = ranking[0][0]>=.68 and ranking[0][0]-ranking[1][0]>=.03
        # 超粗衬线导出（墨占比≈32%）在全部本地字体下 IoU 上限≈0.66；此通道要求更大分差并由孔洞拓扑兜底。
        heavy = .65<=ranking[0][0]<.68 and ranking[0][0]-ranking[1][0]>=.10
        if not (strong or heavy):return None
        labels.append(ranking[0][1]);scores.append(round(ranking[0][0],4))
    if labels!=list('ABCD') or [holes(image.crop(b)) for b in boxes]!=[1,2,0,1]:return None
    return {'labels':labels,'centers':[(b[0]+b[2])/2 for b in boxes],
            'caption_top_ratio':(min(b[1] for b in boxes)-2)/image.height,
            'method':'font-shape-topology-v1','glyph_scores':scores}
