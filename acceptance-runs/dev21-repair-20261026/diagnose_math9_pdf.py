"""Capture exact failed final artifacts; keep the mechanical gate enabled."""
from pathlib import Path
from unittest.mock import patch
import runpy,json
from io import BytesIO
from zipfile import ZipFile
from lxml import etree as ET
from collections import Counter
from pypdf import PdfReader
from services.reference_layout.native_model import NS
from services.reference_layout.native_pdf_gate import validate_native_pdf
out=Path(__file__).parent
def check(docx,pdf,baseline):
 for ext,data in [('docx',docx),('pdf',pdf)]: (out/f'math9-final-unvalidated.{ext}').write_bytes(data)
 with ZipFile(BytesIO(docx)) as z:root=ET.fromstring(z.read('word/document.xml'))
 expected=''.join(root.xpath('//w:body//w:t/text()',namespaces=NS));actual=''.join(p.extract_text() or '' for p in PdfReader(BytesIO(pdf)).pages)
 missing=Counter(''.join(expected.split()))-Counter(''.join(actual.split()))
 print('MISSING',missing)
 (out/'math9-missing-glyphs.json').write_text(json.dumps(dict(missing),ensure_ascii=False,indent=2))
 return validate_native_pdf(docx,pdf,baseline)
with patch('services.reference_layout.native_pdf_gate.validate_native_pdf',side_effect=check):
 runpy.run_path(str(out/'render_math9.py'),run_name='__main__')
