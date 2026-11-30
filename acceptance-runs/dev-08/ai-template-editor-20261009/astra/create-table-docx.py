"""Small answer-free DOCX fixture for real parser table acceptance."""
from pathlib import Path
from docx import Document
from docx.shared import Cm,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
out=Path(__file__).parent/'synthetic'/'table-two-questions.docx'
d=Document();section=d.sections[0];section.page_width=Cm(21);section.page_height=Cm(29.7)
section.top_margin=section.bottom_margin=Cm(2);section.left_margin=section.right_margin=Cm(2.2)
for name in ['Normal','Title','Heading 1']:
 style=d.styles[name];style.font.name='Arial Unicode MS';style.font.color.rgb=RGBColor(0,0,0)
 style.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'Arial Unicode MS')
 for border in list(style.element.iter(qn('w:pBdr'))):border.getparent().remove(border)
style=d.styles['Normal'];style.font.size=Pt(13);style.paragraph_format.line_spacing=1.35;style.paragraph_format.space_after=Pt(10)
d.styles['Title'].font.size=Pt(19);d.styles['Heading 1'].font.size=Pt(15)
p=d.add_paragraph('合成测试 数据观察练习',style='Title');p.alignment=WD_ALIGN_PARAGRAPH.CENTER
d.add_paragraph('本卷为表格与题目结构验收的合成样本，共两题，不附参考答案。')
p=d.add_paragraph('时间：10分钟    满分：5分');p.alignment=WD_ALIGN_PARAGRAPH.CENTER
d.add_paragraph('一、数据观察（5分）',style='Heading 1')
d.add_paragraph('阅读下列数据表，完成第1题和第2题。')
t=d.add_table(rows=2,cols=2);t.autofit=False
for row,values in zip(t.rows,[['项目','数量'],['甲组','12']]):
 for cell,value in zip(row.cells,values):
  cell.text=value;cell.width=Cm(7.5);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
  for p in cell.paragraphs:p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.space_before=Pt(6);p.paragraph_format.space_after=Pt(6)
pr=t._tbl.tblPr;borders=OxmlElement('w:tblBorders')
for side in ['top','left','bottom','right','insideH','insideV']:
 x=OxmlElement('w:'+side);x.set(qn('w:val'),'single');x.set(qn('w:sz'),'6');x.set(qn('w:color'),'D9D9D9');borders.append(x)
pr.append(borders)
for cell in t.rows[0].cells:
 shading=OxmlElement('w:shd');shading.set(qn('w:fill'),'E8EEF5');cell._tc.get_or_add_tcPr().append(shading)
d.add_paragraph('')
d.add_paragraph('1. 根据表格填空：甲组的数量是________。（2分）')
d.add_paragraph('2. 乙组的数量比甲组多3。请列式计算乙组的数量。（3分）')
d.add_paragraph('列式与计算：________________________________________________')
d.core_properties.title='合成测试 数据观察练习';d.core_properties.author='';d.core_properties.comments=''
d.save(out);print(out)
