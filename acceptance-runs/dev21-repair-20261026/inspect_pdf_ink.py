"""Read-only original ink inventory, explicitly not a layout acceptance."""
import json,sys
from pathlib import Path
from services.reference_layout.pdf_ink_regions import source_ink_regions
root=Path(__file__).parent;name=sys.argv[1];state=json.loads((root/f'{name}-repair-state.json').read_text())['state']
rows,pictures=source_ink_regions((root/f'{name}-original.pdf').read_bytes(),state['reference_layout']['layout'])
(root/f'{name}-unclassified-ink.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
folder=root/f'{name}-unclassified-ink';folder.mkdir(exist_ok=True)
for n,raw in enumerate(pictures,1):(folder/f'{n}.png').write_bytes(raw)
print([(row['page'],len(row['regions'])) for row in rows])
