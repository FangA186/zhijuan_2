"""New synthetic image upload and ordinary HTTP preview; no chooser or model."""
import base64
import hashlib
import json
from pathlib import Path
import urllib.request
from PIL import Image, ImageDraw, ImageFont

OUT=Path(__file__).resolve().parent
DEST=OUT/'fresh-image-upload.json'
assert not DEST.exists()
image=Image.new('RGB',(1240,1754),'white')
draw=ImageDraw.Draw(image)
font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Unicode.ttf',36)
lines=['2026-10-05 Astra 高一英语合成验收卷','满分2分  考试时间5分钟  共1页',
       '一、单项选择题（共1小题，每题2分）','1. Which word means correct and exact?',
       'A. accurate     B. harsh     C. angry     D. narrow','第1页']
for index,line in enumerate(lines):
    draw.text((65,90+index*80),line,font=font,fill='black')
file=OUT/'fresh-synthetic-english.png'
image.save(file)
data=file.read_bytes()
base='http://127.0.0.1:8018/v1/exams'
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def get(path):
    with opener.open(base+path,timeout=30) as response:return json.load(response)
before=get('/templates/current-selection')
request={'target_region':before['target_region'],'source_region':None,
    'curriculum':{'textbook_id':'1dd3661a-77ff-49cc-acff-bc608fcdd9cf','subject':'英语','grade':'高一','volume':'必修 第一册'},
    'purpose':'review','files':[{'filename':file.name,'content_base64':base64.b64encode(data).decode()}]}
req=urllib.request.Request(base+'/templates/upload',method='POST',headers={'Content-Type':'application/json'},
    data=json.dumps(request,ensure_ascii=False).encode())
with opener.open(req,timeout=60) as response:
    status=response.status
    template=json.load(response)
ref=template['file_refs'][0]
preview='http://127.0.0.1:8018'+ref['preview_url']
with opener.open(preview,timeout=30) as response:
    preview_status=response.status
    body=response.read()
after=get('/templates/current-selection')
result={'executor':'GPT-6-Astra','status':'PASS' if status==201 and preview_status==200 and body==data and before==after else 'FAIL',
    'upload_http':status,'preview_http':preview_status,'preview_url':preview,'template_id':template['template_id'],
    'complete':template['complete'],'review_items':template['review_items'],'selection_unchanged':before==after,
    'original_sha256':hashlib.sha256(data).hexdigest(),'http_preview_sha256':hashlib.sha256(body).hexdigest(),
    'source_kind':'new_synthetic_image_not_network_paper','model_calls':0,'file_chooser_verified':False}
DEST.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False))
