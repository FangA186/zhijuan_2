"""Private local derivative comparison, prints metadata only."""
from pathlib import Path
from io import BytesIO
import json, sys
from pypdf import PdfReader
from PIL import Image, ImageChops
from services.template_search.preview import render_pdf_page
base = Path(__file__).parent
variant = sys.argv[1]
a = (base/'normalization-source.pdf').read_bytes(); b = (base/f'{variant}.pdf').read_bytes()
ar, br = PdfReader(BytesIO(a)), PdfReader(BytesIO(b)); rows = []; crops = []
for i, (pa, pb) in enumerate(zip(ar.pages, br.pages), 1):
    ia = Image.open(BytesIO(render_pdf_page(a, i))).convert('RGB')
    ib = Image.open(BytesIO(render_pdf_page(b, i))).convert('RGB')
    row = {'page': i, 'source_size_pt': [float(pa.mediabox.width), float(pa.mediabox.height)],
           'normalized_size_pt': [float(pb.mediabox.width), float(pb.mediabox.height)],
           'source_chars': len(pa.extract_text()), 'normalized_chars': len(pb.extract_text())}
    if ia.size == ib.size:
        diff = ImageChops.difference(ia, ib); hist = diff.convert('L').histogram(); box = diff.getbbox()
        row.update(changed_pixels=sum(hist[1:]), diff_bbox_px=box)
        if box:
            x0,y0,x1,y1 = box; box = (max(0,x0-8), max(0,y0-8), x1+8,y1+8)
            ca,cb = ia.crop(box),ib.crop(box); panel=Image.new('RGB',(ca.width*2,ca.height),'white')
            panel.paste(ca,(0,0));panel.paste(cb,(ca.width,0));crops.append(panel)
    ia.save(base/f'{variant}-source-{i}.png'); ib.save(base/f'{variant}-{i}.png');rows.append(row)
if crops:
    panel=Image.new('RGB',(max(x.width for x in crops),sum(x.height+10 for x in crops)),'white');y=0
    for image in crops: panel.paste(image,(0,y));y+=image.height+10
    panel.save(base/f'{variant}-private-comparison.png')
report={'source_pages':len(ar.pages),'normalized_pages':len(br.pages),'pages':rows,'accepted':False}
(base/f'{variant}-comparison.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
