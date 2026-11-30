"""Apply explicit page-reviewed furniture selections; no student publication."""
from pathlib import Path
import hashlib,json
from services.reference_layout.pdf_reviewed_furniture import inventory,retain_reviewed
r=Path(__file__).parent;folder=r/'yunnan-reviewed-furniture';folder.mkdir(exist_ok=True);manifests=[]
ink_ids={1:[],3:[],4:[2,3,4,5],5:list(range(1,13)),6:[1],7:list(range(1,9)),8:list(range(1,7))}
shade_ids={6:[547,770],7:[121,122],8:[178]}
for p in range(1,9):
 raw=(r/'yunnan-background-review'/f'{p}.png').read_bytes();a,parts=inventory(raw)
 if p==2:
  selected=[c for c in parts['ink']['components'] if (c['id']==154 or (390<=c['bbox_px'][0]<=1370 and 310<=c['bbox_px'][1]<=525))]
 else:selected=[c for c in parts['ink']['components'] if c['id'] in ink_ids[p]]
 manifest={'page':p,'cleared_sha256':hashlib.sha256(raw).hexdigest(),'ink':selected,
  'shade':[c for c in parts['shade']['components'] if c['id'] in shade_ids.get(p,[])],
  'scope':'reviewed decorative frames, rules and icons only; not student acceptance'}
 cleaned=retain_reviewed(raw,manifest);(folder/f'{p}.png').write_bytes(cleaned)
 manifest['retained_sha256']=hashlib.sha256(cleaned).hexdigest();manifests.append(manifest)
(r/'yunnan-reviewed-furniture-manifest.json').write_text(json.dumps(manifests,ensure_ascii=False,indent=2))
print('Retained reviewed furniture on 8 pages; no student output registered')
