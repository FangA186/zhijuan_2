"""Page-count/contact evidence from this batch's exact uploaded source previews."""
import json,math
from io import BytesIO
from pathlib import Path
from PIL import Image,ImageDraw
from services.api.settings import settings
from services.workbench.repository import WorkbenchRepository
from services.template_documents.repository import TemplateDocumentRepository
from services.template_search.storage import TemplateFileStore
OUT=Path(__file__).resolve().parent
for row in json.loads((OUT/'matrix.json').read_text()):
    if row['case'] not in (0,1,3,4):continue
    session=WorkbenchRepository().get(row['session_id']);structure=session['state'].get('structure')
    if not structure:continue
    bundle=TemplateDocumentRepository().get_source_bundle(structure['template_id'])
    assets=[a for a in bundle['assets'] if a.get('role')=='page_preview']
    canvas=Image.new('RGB',(1200,850*math.ceil(len(assets)/2)), 'white');draw=ImageDraw.Draw(canvas)
    for index,asset in enumerate(assets):
        image=Image.open(BytesIO(TemplateFileStore().read(asset['storage_key']))).convert('RGB')
        image.thumbnail((580,810))
        x=(index%2)*600+10;y=(index//2)*850+30
        canvas.paste(image,(x,y));draw.text((x,y-20),f'Physical page {index+1}',fill='black')
    target=OUT/f'case-{row["case"]}-source-pages.jpg';canvas.save(target,quality=90)
    print(row['case'],len(assets),target.name)
