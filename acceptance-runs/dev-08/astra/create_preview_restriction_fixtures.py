"""Explicit partial-preview and benign-watermark synthetic PDF fixtures."""
from pathlib import Path
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

OUT = Path(__file__).resolve().parent / "fixtures-embedded"
pdfmetrics.registerFont(TTFont("AstraPreviewCJK", "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"))
cases = {"astra-explicit-partial-preview.pdf": "仅展示前1页，剩余试题需付费查看完整试卷。",
         "astra-benign-preview-watermark.pdf": "仅供预览（本文件展示完整试卷）。"}
for name, marker in cases.items():
    lines = ["Astra 独立验收合成参考卷", "满分10分  考试时间20分钟  共1页", marker,
             "一、选择题（共2小题，每题5分）", "1. 合成句子中的景物是什么？（分值5分）",
             "A. 河流  B. 山峰  C. 海洋  D. 沙漠", "2. 合成文本描写了什么季节？（分值5分）",
             "A. 春季  B. 夏季  C. 秋季  D. 冬季", "第1页"]
    canvas = Canvas(str(OUT / name), pagesize=(595, 842))
    canvas.setFont("AstraPreviewCJK", 14)
    for index, line in enumerate(lines):
        canvas.drawString(35, 790 - index * 32, line)
    canvas.save()
    print(name)
