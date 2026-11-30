from pathlib import Path
from io import BytesIO
import importlib.util, tempfile, subprocess, os, json
from unittest.mock import patch
from docx import Document
from docx.oxml.ns import qn
from services.template_documents.source_fonts import font_environment
from services.template_documents.source_conversion import docx_to_pdf
from services.template_documents.font_requirements import missing_render_fonts
out = Path('acceptance-runs/local-font-config-20261114')
spec = importlib.util.spec_from_file_location('before', out/'source_fonts.before.py')
before = importlib.util.module_from_spec(spec); spec.loader.exec_module(before)
doc = Document()
for face in ['宋体','楷体_GB2312','黑体','Noto Serif CJK SC']:
 run = doc.add_paragraph().add_run(face+'：春天来了，学生认真答题。123456 ABC')
 run.font.name = face
 run._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),face)
buf = BytesIO(); doc.save(buf); data = buf.getvalue()
result = {}
for label, fn in [('before',before.font_environment),('after',font_environment)]:
 with tempfile.TemporaryDirectory() as d:
  env = {**os.environ,**fn(Path(d))}
  result[label] = {face: subprocess.check_output(['fc-match','-f','%{family} | %{file}',face],env=env,text=True) for face in ['宋体','楷体_GB2312','黑体','Noto Serif CJK SC']}
  result[label]['missing'] = missing_render_fonts(data,env)
 with patch('services.template_documents.source_conversion.font_environment',fn):
  (out/(label+'.pdf')).write_bytes(docx_to_pdf(data))
 result[label]['pdf_fonts'] = subprocess.check_output(['pdffonts',str(out/(label+'.pdf'))],text=True)
(out/'probe.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
print(json.dumps(result,ensure_ascii=False,indent=2))
