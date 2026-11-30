"""Same-rasterizer PDF geometry/text/pixels, ignoring metadata file hashes."""
import hashlib
import json
from pathlib import Path
import re

import pypdfium2 as pdfium
from pypdf import PdfReader
from PIL import ImageChops, ImageStat

root=Path('acceptance-runs/backend-layout-feasibility-20261016/converter/configured-runtime')
reference=Path('acceptance-runs/native-word-20261016/development-v6/student-render/student.pdf')
current=root/'backend-student.pdf'
a,b=pdfium.PdfDocument(reference),pdfium.PdfDocument(current)
ar,br=PdfReader(reference),PdfReader(current)
rows=[]
def font_names(page):
 resources=page.get('/Resources',{}).get_object()
 fonts=resources.get('/Font',{}).get_object()
 return sorted({re.sub(r'^/[A-Z]{6}\+','',str(f.get_object().get('/BaseFont',''))) for f in fonts.values()})
for index in range(min(len(a),len(b))):
 x,y=a[index],b[index]
 xt,yt=x.get_textpage(),y.get_textpage()
 tx,ty=xt.get_text_range(),yt.get_text_range()
 left,right=x.render(scale=1.5).to_pil().convert('RGB'),y.render(scale=1.5).to_pil().convert('RGB')
 right.save(root/f'backend-page-{index+1}.png')
 same_size=left.size==right.size
 diff=ImageChops.difference(left,right) if same_size else None
 max_channels=ImageChops.lighter(ImageChops.lighter(*diff.split()[:2]),diff.split()[2]) if diff else None
 rows.append({'page':index+1,'reference_size_pt':list(x.get_size()),'backend_size_pt':list(y.get_size()),
  'raster_size_equal':same_size,'pixels_identical':bool(diff is not None and diff.getbbox() is None),
  'changed_pixels':left.width*left.height-max_channels.histogram()[0] if max_channels else None,
  'mean_abs_channel_diff':ImageStat.Stat(diff).mean if diff else None,
  'normalized_text_equal':re.sub(r'\s+','',tx)==re.sub(r'\s+','',ty),
  'reference_font_families':font_names(ar.pages[index]),'backend_font_families':font_names(br.pages[index])})
 xt.close();yt.close();x.close();y.close()
result={'source_docx_sha256':json.loads((root/'backend-student.json').read_text())['source_sha256'],
 'reference_pdf_sha256':hashlib.sha256(reference.read_bytes()).hexdigest(),
 'backend_pdf_sha256':hashlib.sha256(current.read_bytes()).hexdigest(),
 'reference_pages':len(a),'backend_pages':len(b),'rasterizer':'PDFium5.14.0, scale=1.5, identical per PDF',
 'pages':rows,'geometry_all_equal':len(a)==len(b) and all(r['reference_size_pt']==r['backend_size_pt'] for r in rows),
 'normalized_text_all_equal':len(a)==len(b) and all(r['normalized_text_equal'] for r in rows),
 'pixels_all_identical':len(a)==len(b) and all(r['pixels_identical'] for r in rows),
 'limitation':'This validates same v6 source render conditions, not new question generation or all-font compatibility.'}
a.close();b.close()
(root/'comparison.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
print(json.dumps({k:v for k,v in result.items() if k in ['geometry_all_equal','normalized_text_all_equal','pixels_all_identical']}))
print([(r['page'],r['changed_pixels'],r['backend_font_families']) for r in rows])
