"""Re-read only three OCR lines whose bounding boxes incorrectly include icons."""
from pathlib import Path
from io import BytesIO
import json,hashlib
import pypdfium2 as pdfium
from services.reference_layout.image_vision import _run
root=Path(__file__).parent;pdf=(root/'yunnan-original.pdf').read_bytes();rows=[]
requests=[('pdf-7-ocr-22',7,(86,480,544,506)),('pdf-8-ocr-5',8,(128,178,188,201)),('pdf-8-ocr-14',8,(128,324,189,348))]
with pdfium.PdfDocument(pdf) as document:
 for source_id,page,box in requests:
  image=document[page-1].render(scale=3).to_pil().crop(tuple(round(v*3) for v in box))
  out=BytesIO();image.save(out,'PNG');raw=out.getvalue();(root/(source_id+'-text-crop.png')).write_bytes(raw)
  result=_run(raw,60,single_orientation=True);rows.append({'source_id':source_id,'page':page,'crop_bbox_pt':box,
   'original_pdf_sha256':hashlib.sha256(pdf).hexdigest(),'crop_sha256':hashlib.sha256(raw).hexdigest(),'result':result})
  print(source_id,result)
(root/'yunnan-targeted-ocr-corrections.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
