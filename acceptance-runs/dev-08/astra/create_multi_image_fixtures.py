"""Create ordered image pages with embedded-font synthetic exam content."""
from pathlib import Path
import sys
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from services.template_search.preview import render_pdf_page

OUT = Path(__file__).resolve().parent / "fixtures-embedded"
pdfmetrics.registerFont(TTFont("AstraOrderedCJK", "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"))
pages = [
    ["Astra 两页有序图片合成卷", "满分10分  考试时间20分钟  共2页",
     "一、选择题（共1小题，每题4分）", "1. 合成句子中描写的景物是什么？",
     "A. 江水  B. 山峰  C. 花园  D. 草原", "第1页"],
    ["二、简答题（共1小题，每题6分）", "2. 阅读合成材料：早晨，孩子帮助父母种下树苗。",
     "依据材料，写出孩子做了什么事情。", "第2页"],
]
path = OUT / "astra-ordered-image-source.pdf"
canvas = Canvas(str(path), pagesize=(595, 842))
for lines in pages:
    canvas.setFont("AstraOrderedCJK", 16)
    for index, line in enumerate(lines):
        canvas.drawString(35, 790 - index * 38, line)
    canvas.showPage()
canvas.save()
for page in (1, 2):
    output = OUT / f"astra-ordered-page-{page}.png"
    output.write_bytes(render_pdf_page(path.read_bytes(), page))
    print(output.name, output.stat().st_size)
