"""Read-only residual-text diagnostics, not a visual acceptance replacement."""
import json
from pathlib import Path
from services.reference_layout.image_vision import _run
root=Path(__file__).parent;rows=[]
for page in range(1,9):
 result=_run((root/'yunnan-background-review'/f'{page}.png').read_bytes(),60,single_orientation=True)
 text=result['orientations'][0]['text'];rows.append({'page':page,'rows':text})
 print(page,[(r['text'],r['confidence']) for r in text])
(root/'yunnan-background-residual-ocr.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
