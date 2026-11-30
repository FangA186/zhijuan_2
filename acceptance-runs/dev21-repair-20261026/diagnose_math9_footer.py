from pathlib import Path
from unittest.mock import patch
from io import BytesIO
from pypdf import PdfReader
import runpy,json
from services.reference_layout.native_plain_footer import verify_plain_footer_pdf
out=Path(__file__).parent
def verify(pdf,report):
 (out/'math9-footer-check.pdf').write_bytes(pdf);(out/'math9-footer-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
 for i,page in enumerate(PdfReader(BytesIO(pdf)).pages):print('PAGE',i+1,(page.extract_text() or '')[-350:])
 return verify_plain_footer_pdf(pdf,report)
with patch('services.reference_layout.native_plain_footer.verify_plain_footer_pdf',side_effect=verify):runpy.run_path(str(out/'render_math9.py'),run_name='__main__')
