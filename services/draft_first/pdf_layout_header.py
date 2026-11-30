"""First-sheet identification frame in the margin; title and exam text stay editable."""
from io import BytesIO
import subprocess
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from PIL import Image, ImageDraw, ImageFont


def _strip_image(width, height):
    from pathlib import Path
    import os
    font_dir = os.getenv('ZHIJUAN_DOCUMENT_FONT_DIR')
    fonts = list(Path(font_dir).rglob('NotoSerifCJKsc-Regular.otf')) if font_dir else []
    font_path = str(fonts[0]) if fonts else subprocess.check_output(
        ['fc-match', '-f', '%{file}', 'Noto Serif CJK SC'], text=True, timeout=5)
    scale = 3
    w,h = round(width*scale),round(height*scale)
    image = Image.new('RGB',(w,h),'white')
    draw = ImageDraw.Draw(image)
    draw.rectangle((1,1,w-2,h-2),outline='black',width=2)
    font = ImageFont.truetype(font_path, round(10*scale))
    for i, label in enumerate(['请考生完整准确填写以下信息','姓名　　　　准考证号','考场号　　　　座位号']):
        x = round((i+.5)*w/3)
        if i:
            draw.line([(round(i*w/3),0),(round(i*w/3),h)],fill='black',width=2)
        line = Image.new('RGB',(h-4,max(1,w//3-4)),'white')
        label_draw = ImageDraw.Draw(line)
        label_draw.text((line.width//2,line.height//2),label,font=font,fill='black',anchor='mm')
        rotated = line.transpose(Image.Transpose.ROTATE_90)
        image.paste(rotated,(x-rotated.width//2,2))
    buf = BytesIO()
    image.save(buf,format='PNG')
    buf.seek(0)
    return buf


def _strip(section, box):
    x,y,right,bottom = box
    section.different_first_page_header_footer = True
    p = section.first_page_header.paragraphs[0]
    anchor_picture(p,_strip_image(right-x,bottom-y),x,y,right-x,bottom-y,'考生信息栏')


def anchor_picture(p,image,x,y,width,height,label):
    shape = p.add_run().add_picture(image,width=Pt(width),height=Pt(height))
    inline = shape._inline
    anchor = OxmlElement('wp:anchor')
    for name,val in dict(distT='0',distB='0',distL='0',distR='0',simplePos='0',relativeHeight='0',
                         behindDoc='1',locked='0',layoutInCell='1',allowOverlap='1').items():
        anchor.set(name,val)
    pos = OxmlElement('wp:simplePos')
    pos.set('x','0')
    pos.set('y','0')
    anchor.append(pos)
    for tag, offset in [('H',x),('V',y)]:
        pos = OxmlElement('wp:position'+tag)
        pos.set('relativeFrom','page')
        coord = OxmlElement('wp:posOffset')
        coord.text = str(int(Pt(offset)))
        pos.append(coord)
        anchor.append(pos)
    for child in list(inline):
        if child.tag == qn('wp:docPr'):
            anchor.append(OxmlElement('wp:wrapNone'))
            child.set('descr',label)
        anchor.append(child)
    inline.getparent().replace(inline,anchor)


def add_pdf_header(document, spec, title):
    section = document.sections[0]
    profile = spec['layout_preferences']['layout_profile']
    if profile['sections'][0]['native_columns'] == 2:
        section._sectPr.xpath('./w:cols')[0].set(qn('w:sep'),'1')
    if profile.get('scan_form'):
        from .pdf_exam_stationery import style_exam, exam_heading
        style_exam(document)
        exam_heading(document,spec,title)
        return
    if profile.get('identity_box_pt'):
        _strip(section,profile['identity_box_pt'])
    else:
        document.add_paragraph('姓名：____________　准考证号：____________')
    heading = document.add_heading(title, 0)
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    info = document.add_paragraph(f"考试时间：{spec['duration_minutes']} 分钟")
    info.alignment = WD_ALIGN_PARAGRAPH.CENTER
