"""Capture failing probe diagnostics without bypassing any validation."""
from pathlib import Path
from unittest.mock import patch
import json,runpy,difflib
import pypdfium2 as pdfium
from services.reference_layout.native_source_flow_probe import make_flow_probe
from services.reference_layout.native_linebox_pdf import unchanged_probe
out=Path(__file__).parent
calls=[]
def probe(data,ids,split_ids=()):
 calls.append({'split_ids':list(split_ids)})
 (out/f'measure-{len(calls)}.docx').write_bytes(data)
 return make_flow_probe(data,ids,split_ids)
def check(a,b):
 try:return unchanged_probe(a,b)
 except ValueError:
  (out/'failing-baseline.pdf').write_bytes(a);(out/'failing-probe.pdf').write_bytes(b)
  rows=[]
  with pdfium.PdfDocument(a) as x,pdfium.PdfDocument(b) as y:
   for i in range(min(len(x),len(y))):
    p=x[i].get_textpage().get_text_range();q=y[i].get_textpage().get_text_range()
    diff=list(difflib.unified_diff(p.splitlines(),q.splitlines()))
    if diff:rows.append({'page':i+1,'diff':diff})
  (out/'failing-probe-diff.json').write_text(json.dumps({'calls':calls,'diff':rows},ensure_ascii=False,indent=2))
  raise
with patch('services.reference_layout.native_source_flow.make_flow_probe',side_effect=probe),patch('services.reference_layout.native_source_flow.unchanged_probe',side_effect=check):
 runpy.run_path(str(out/'render_math9.py'),run_name='__main__')
