"""Prepare review-only paper furniture; do not register or approve student files."""
import json
from pathlib import Path
from services.reference_layout.pdf_layout_background import cleared_backgrounds
root=Path(__file__).parent;record=json.loads((root/'yunnan-component-source-record.json').read_text())
figures=[{'page':p['page'],'bbox':e['bbox']} for p in record['layout']['pages'] for e in p['elements'] if e.get('type')=='image']
pages,reports=cleared_backgrounds((root/'yunnan-original.pdf').read_bytes(),record['layout'],figures)
folder=root/'yunnan-background-review';folder.mkdir(exist_ok=True)
for n,raw in enumerate(pages,1):(folder/f'{n}.png').write_bytes(raw)
(root/'yunnan-background-review.json').write_text(json.dumps(reports,indent=2))
print('Prepared',len(pages),'unapproved background previews')
