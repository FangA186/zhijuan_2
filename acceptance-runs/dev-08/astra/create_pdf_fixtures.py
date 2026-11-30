"""Synthetic one-page references for independent DEV-08 acceptance."""
from pathlib import Path
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from pypdf import PdfReader

OUT = Path(__file__).resolve().parent / "fixtures-embedded"
OUT.mkdir(exist_ok=True)
pdfmetrics.registerFont(TTFont("AstraEmbeddedCJK", "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"))

SIMPLE = ["Astra 独立验收合成参考卷", "满分10分  考试时间20分钟  共1页",
          "一、选择题（共2小题，每题5分）",
          "1. 合成材料中的景物是什么？（分值5分）", "A. 江水  B. 山峰  C. 田野  D. 沙漠",
          "2. 合成作者描写了哪个季节？（分值5分）", "A. 春季  B. 夏季  C. 秋季  D. 冬季", "第1页"]
PAPERS = {
    "astra-complete.pdf": SIMPLE,
    "astra-summary-only.pdf": SIMPLE[:3] + ["第1页"],
    "astra-missing-page.pdf": [line.replace("共1页", "共2页") for line in SIMPLE],
    "astra-material-groups.pdf": ["Astra 独立验收语文合成卷", "满分16分  考试时间30分钟  共1页",
        "二、古诗文阅读（共4小题）", "本参考结构采用《劝学》，新卷篇目由教师另选。",
        "材料一：清晨，合成作者沿江步行，看见水面倒映树影。",
        "1. 概括材料一中合成作者的活动。（分值1分）",
        "2. 材料一中水面倒映的是____。（分值2分）",
        "材料二：傍晚，合成作者走过田野，听见微风吹动稻叶。",
        "3. 概括材料二描写的环境。（分值1分）",
        "4. 材料二中的声音来自____。（分值2分）",
        "五、写作（共1小题，每题10分）", "5. 以一次成长经历为主题写记叙文。（分值10分）", "第1页"],
}

for name, lines in PAPERS.items():
    path = OUT / name
    canvas = Canvas(str(path), pagesize=(595, 842))
    canvas.setTitle("DEV-08 synthetic acceptance fixture")
    canvas.setFont("AstraEmbeddedCJK", 13)
    for index, line in enumerate(lines):
        canvas.drawString(38, 795 - index * 28, line)
    canvas.save()
    extracted = PdfReader(str(path)).pages[0].extract_text()
    assert "独立验收" in extracted and "满分" in extracted
    print(name, "page_count=1", "text_extraction=PASS")
