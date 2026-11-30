"""Answer-free physical-source samples; no model or database calls."""
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader
from PIL import Image
import subprocess
OUT=Path(__file__).parent/'synthetic'
pdfmetrics.registerFont(TTFont('CJK','/System/Library/Fonts/Supplemental/Arial Unicode.ttf'))
c=canvas.Canvas(str(OUT/'text-complex.pdf'),pagesize=(600,800))
def line(text,y,size=17):
 c.setFont('CJK',size);c.drawString(45,y,text)
line('合成来源覆盖测试（不含答案）',755,22)
line('一、阅读材料：山间观察记录',713)
line('PAGE_ONE_ALPHA 小明沿山路观察树木，记录如下。',677)
line('表格：比较下列三天的观察记录。',641)
for x in (45,180,315,450):c.line(x,495,x,620)
for y in (495,535,575,620):c.line(45,y,450,y)
for x,t in zip((58,195,330),('日期','甲组','乙组')):line(t,590) if False else c.drawString(x,590,t)
for y,row in [(548,['周一','8','3']),(508,['周二','5','9'])]:
 for x,t in zip((58,195,330),row):c.drawString(x,y,t)
line('公式：保留分数结构，不将分子分母合并。',459)
c.setFont('CJK',24);c.drawString(80,410,'x + 1');c.line(65,400,180,400);c.drawString(112,368,'2');c.drawString(205,390,'+ y² = 10')
line('图形：观察三角形，描述边角关系。',320)
p=c.beginPath();p.moveTo(85,160);p.lineTo(270,160);p.lineTo(140,285);p.close();c.drawPath(p,stroke=1,fill=0)
for x,y,t in [(64,147,'A'),(278,147,'B'),(137,295,'C')]:c.drawString(x,y,t)
line('共享材料继续在下一页；请勿在此断开题组。',104)
c.showPage();line('二、跨页材料续接',750,22)
line('PAGE_TWO_BETA 继续记录：第二天山间起了薄雾。',690)
line('1. 比较表格中的观察结果并说明理由。（4分）',634)
line('2. 结合第一页图形，写出你的观察。（6分）',578)
line('材料结束。没有参考答案。',510)
c.save()
pdftoppm='/Users/fangzengxing/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override/pdftoppm'
subprocess.run([pdftoppm,'-scale-to','1800','-png',str(OUT/'text-complex.pdf'),str(OUT/'scan-page')],check=True)
sc=canvas.Canvas(str(OUT/'scanned-complex.pdf'),pagesize=(600,800))
for p in sorted(OUT.glob('scan-page-*.png')):sc.drawImage(str(p),0,0,width=600,height=800);sc.showPage()
sc.save()
mc=canvas.Canvas(str(OUT/'mixed-text-image.pdf'),pagesize=(600,800));mc.setFont('CJK',18);mc.drawString(40,760,'TEXT_HEADER_MIXED 图像正文紧接标题')
mc.drawImage(str(OUT/'scan-page-1.png'),40,40,width=500,height=667);mc.save()
print({'created':['text-complex.pdf','scanned-complex.pdf','mixed-text-image.pdf'],'multi_image_files':[p.name for p in sorted(OUT.glob('scan-page-*.png'))]})
