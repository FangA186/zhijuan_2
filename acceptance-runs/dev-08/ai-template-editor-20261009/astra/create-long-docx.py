"""Long synthetic source only; never includes answers or the real-paper oracle."""
from pathlib import Path
import json,hashlib
from docx import Document
from docx.shared import Cm,Pt,RGBColor
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
out=Path(__file__).parent/'synthetic';d=Document();s=d.sections[0];s.page_width=Cm(21);s.page_height=Cm(29.7);s.top_margin=s.bottom_margin=Cm(2);s.left_margin=s.right_margin=Cm(2.2)
for name in ('Normal','Title','Heading 1','Heading 2'):
 style=d.styles[name];style.font.name='Arial Unicode MS';style.font.color.rgb=RGBColor(0,0,0);style.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'Arial Unicode MS')
 for border in list(style.element.iter(qn('w:pBdr'))):border.getparent().remove(border)
d.styles['Normal'].font.size=Pt(11);d.styles['Normal'].paragraph_format.line_spacing=1.25;d.styles['Normal'].paragraph_format.space_after=Pt(6);d.styles['Title'].font.size=Pt(18);d.styles['Heading 1'].font.size=Pt(15);d.styles['Heading 2'].font.size=Pt(13)
d.add_paragraph('合成测试 长材料阅读练习',style='Title');d.add_paragraph('本卷使用两篇虚构观察材料验证长文完整保留，共15题，不附参考答案。');d.add_paragraph('时间：60分钟    满分：30分')
river=('记录时，大家先沿着固定的步道走到河边，再把看到的现象写进本子。有人注意水面的颜色，有人留意岸边植物的形态，也有人记录经过桥头的人怎样停下来观察。带队者提醒大家，描述应当区分亲眼看到的情况和自己的推测，不能因为一句话听起来完整，就把没有观察到的内容添进去。'
'小组没有急着把所有记录合成一句结论，而是保留了不同位置、不同时间的细节。回到教室后，大家把记录按先后顺序摊在桌上，寻找能够相互印证的内容。遇到说法不一致的地方，他们先标明待核对，再约定下次用相同方式继续观察。每一条补充都写在原记录之后，原来不够准确的句子也保留下来，方便回顾认识是怎样变化的。')
library=('整理时，大家先把同一层书架上的书放到一起，再逐本检查封面、书脊和登记卡。有的书题名相近，内容却不相同；有的书属于同一系列，但出版次序需要仔细核对。负责登记的同学提醒大家，不能只凭封面的颜色决定一本书的位置，也不能因为某一本书很受欢迎，就忽略旁边暂时无人借阅的书。'
'讨论结束后，小组把分歧写进工作记录，并选择一种便于查找、也便于以后调整的方法。每次移动都记录原来的位置和新的位置，遇到信息不完整的登记卡便留出待核对标记。图书角逐渐整齐起来，但大家没有把整齐当作唯一目标，而是继续观察读者能否找到需要的书，能否理解借阅说明，并愿意把使用中的困难反馈给整理小组。')
count=28
materials=[]
for index,(heading,base,place) in enumerate([('一、河边观察记录（16分）',river,'河边'),('二、图书角整理记（14分）',library,'图书角')],1):
 d.add_paragraph(heading,style='Heading 1');d.add_paragraph(f'材料{index}',style='Heading 2');parts=[]
 for i in range(1,count+1):
  text=f'【记录{i:02d}】第{i}次来到{place}时，组员先回顾上次留下的问题，再确定当天需要重点记录的事项。'+base+f'这一次记录的末尾，大家写下编号{i:02d}，把已经核对的内容与仍需补充的内容分开，以便下一次继续。'
  d.add_paragraph(text);parts.append(text)
 materials.append(parts)
 questions=range(1,9) if index==1 else range(9,16)
 for q in questions:
  prompts=['概括小组采用的记录方法。','说明保留待核对标记的作用。','比较观察事实与个人推测的区别。','结合材料说明为什么保留原记录。','概括组员处理分歧的步骤。','说明再次观察前需要准备什么。','选择一个细节，分析它在记录中的作用。','为后续工作提出一项合理建议。']
  d.add_paragraph(f'{q}. {prompts[(q-1)%len(prompts)]}（2分）')
 d.add_paragraph('本部分材料与题目结束。')
p=out/'long-two-materials-fifteen-questions.docx';d.save(p)
texts=[x.text for x in d.paragraphs if x.text.strip()];chars=sum(map(len,texts));assert chars>16000
expect={'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'source_characters':chars,'material_count':2,'paragraphs_per_material':count,'question_labels':list(range(1,16)),'question_scores_x100':[200]*15,'section_scores_x100':[1600,1400],'total_score_x100':3000,'answer_key_present':False,'note':'Expectation stays in acceptance only; parser receives original DOCX source, never this JSON.'}
(out/'long-two-materials-expectation.json').write_text(json.dumps(expect,ensure_ascii=False,indent=2)+'\n');print(expect)
