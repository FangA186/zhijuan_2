"""Synthetic no-content-private test of run hyperlink typography invariance."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[4]))
import services.api.settings
from docx import Document
from docx.shared import Pt,RGBColor
from docx.enum.text import WD_LINE_SPACING,WD_ALIGN_PARAGRAPH
from io import BytesIO
from services.reference_layout.native_linebox_probe import make_probe
from services.reference_layout.native_linebox_pdf import unchanged_probe
from services.template_documents.source_conversion import docx_to_pdf
for mode in ['chinese','latin-single','latin-chars']:
 d=Document(); d.styles['Normal'].paragraph_format.space_after=Pt(0)
 p=d.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY;p.paragraph_format.line_spacing_rule=WD_LINE_SPACING.EXACTLY;p.paragraph_format.line_spacing=Pt(18)
 text=('用于排版测量的普通文字。'*24) if mode=='chinese' else 'alpha beta gamma delta '*30
 tokens=[text] if mode in {'chinese','latin-single'} else list(text)
 for t in tokens:
  r=p.add_run(t);r.font.name='Times New Roman';r.font.size=Pt(12);r.font.color.rgb=RGBColor(0,0,0);r.font.underline=False
 p=d.add_paragraph('Next anchor.');p.paragraph_format.line_spacing_rule=WD_LINE_SPACING.EXACTLY;p.paragraph_format.line_spacing=Pt(18)
 for r in p.runs:r.font.name='Times New Roman';r.font.size=Pt(12)
 out=BytesIO();d.save(out);raw=out.getvalue();marked,_=make_probe(raw,['xml-p1','xml-p2']);base=docx_to_pdf(raw);probe=docx_to_pdf(marked)
 try:unchanged_probe(base,probe);print(mode,'PASS')
 except ValueError as e:print(mode,str(e))
