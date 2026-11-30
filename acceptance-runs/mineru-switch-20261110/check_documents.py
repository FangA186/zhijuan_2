"""Standalone real-file checks with no model API or persistent user data."""
from collections import Counter
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from uuid import uuid4

from PIL import Image, ImageDraw, ImageFont
from docx import Document
from tools.local_runtime import load_dotenv
load_dotenv()
from services.template_search.storage import TemplateFileStore, validate_files
from services.template_documents.parser_selection import bundle_parser
from services.workbench.native_template_workflow import parser_native_input
from services.workbench.native_parser_capability import parser_native_capability

def sample():
    image=Image.new('RGB',(960,380),'white')
    draw=ImageDraw.Draw(image)
    font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',42)
    draw.text((40,50),'Section A. Reading',font=font,fill='black')
    draw.text((40,160),'1. Read the following passage.',font=font,fill='black')
    png=BytesIO()
    image.save(png,'PNG')
    doc=Document()
    doc.add_heading('English practice',level=1)
    table=doc.add_table(rows=2,cols=2)
    table.cell(0,0).merge(table.cell(0,1)).text='Shared material'
    table.cell(1,0).text='1. Reading'
    table.cell(1,1).text='10 points'
    doc.add_picture(BytesIO(png.getvalue()))
    word=BytesIO()
    doc.save(word)
    scan=BytesIO()
    image.save(scan,'PDF',resolution=150)
    return word.getvalue(),scan.getvalue()

sid='6770cf87-6f61-524b-94a3-393a3f6c0f76'
files=json.load(urlopen('http://localhost:8000/v1/workbench/sessions/'+sid))['files']
word,scan=sample()
inputs=[('native.docx',word),('scan.pdf',scan)]
inputs.extend((f['name'],urlopen('http://localhost:8000'+f['download_url']).read())
              for f in files if f['kind']=='original' and f['source_purpose']=='template')
with TemporaryDirectory() as root:
    store=TemplateFileStore(root)
    for i,(name,data) in enumerate(inputs):
        result=bundle_parser('mineru-4.0.12')(validate_files([(name,data)]),str(uuid4()),store)
        print(i,result['file_parser'],len(result['pages']),Counter(s.get('mineru_type') for s in result['segments']),
              result['errors'],result['warnings'],flush=True)
        assert result['complete'] and not result['errors']
        assert all(store.read(a['storage_key']) for a in result['assets'])
        if i==0:
            assert any('colspan="2"' in s['text'] for s in result['segments'])
            assert any(s.get('image_relationship_id') for s in result['segments'])
        elif i==1:
            assert 'Reading' in ' '.join(s['text'] for s in result['segments'])
        if i==2:
            print('reference headings',[(s['page'],s['text']) for s in result['segments'] if any(k in s['text'] for k in ['听力','口语','读写'])])
