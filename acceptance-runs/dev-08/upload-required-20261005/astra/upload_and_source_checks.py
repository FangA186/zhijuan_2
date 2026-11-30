"""New synthetic uploaded PNG and rejection of an actual stored search source."""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys
from PIL import Image,ImageDraw,ImageFont
from http_api import call,OPENER

ROOT=Path(__file__).resolve().parents[4];sys.path.insert(0,str(ROOT))
from services.api import settings
import psycopg
from psycopg.conninfo import conninfo_to_dict,make_conninfo
OUT=Path(__file__).resolve().parent
params=conninfo_to_dict(os.environ['DATABASE_URL']);assert params['host'] in {'localhost','127.0.0.1'}
params['dbname']='zhijuan_dev08_acceptance_20260930'
with psycopg.connect(make_conninfo(**params)) as conn:
    conn.execute('SET TRANSACTION READ ONLY')
    assert conn.execute('SELECT current_database()').fetchone()[0]==params['dbname']
    row=conn.execute("SELECT template_id FROM exam_templates WHERE source_kind='search' ORDER BY template_id LIMIT 1").fetchone()
assert row,'Historical source test must not silently skip'
_,_,source=call('GET','/templates/'+str(row[0]))
code,_,body=call('POST',f"/templates/{source['template_id']}/confirm",{
    'template_version':source['template_version'],'structure_version':source['structure_version'],
    'target_region':source['target_region'],'source_completeness_acknowledged':True})
assert code==422 and body['detail']['code']=='REFERENCE_UPLOAD_REQUIRED'
image=Image.new('RGB',(1240,1754),'white');draw=ImageDraw.Draw(image)
font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Unicode.ttf',36)
lines=['UPREQ Astra 高一英语上传必填验收卷','满分2分  考试时间5分钟  共1页',
    '一、单项选择题（共1小题，每题2分）','1. Which word means correct and exact?',
    'A. accurate     B. harsh     C. narrow     D. angry','第1页']
for i,line in enumerate(lines):draw.text((65,90+i*80),line,font=font,fill='black')
file=OUT/'upload-required-synthetic.png';image.save(file);data=file.read_bytes()
_,_,prior=call('GET','/templates/current-selection');_,etag,spec=call('GET','/current/spec')
request={'target_region':spec['region'],'source_region':None,'curriculum':{
    'textbook_id':spec['material_id'],'subject':spec['subject_label'],'grade':spec['grade_label'],'volume':spec['module']},
    'purpose':spec['purpose'],'files':[{'filename':file.name,'content_base64':base64.b64encode(data).decode()}]}
code,_,template=call('POST','/templates/upload',request);assert code==201
assert template['source_kind']=='upload' and template['complete'] and not template['confirmation_id']
_,_,selection=call('GET','/templates/current-selection');assert selection==prior
url='http://127.0.0.1:8018'+template['file_refs'][0]['preview_url']
with OPENER.open(url,timeout=30) as response:preview=response.read();preview_code=response.status
assert preview_code==200 and data==preview
code,_,confirmed=call('POST',f"/templates/{template['template_id']}/confirm",{
    'template_version':template['template_version'],'structure_version':template['structure_version'],
    'target_region':spec['region'],'source_completeness_acknowledged':True})
assert code==200
spec['confirmed_template']={k:confirmed[k] for k in ('template_id','template_version','structure_version','confirmation_id','target_region')}
code,new_etag,saved=call('PUT','/current/spec',spec,etag);assert code==200
result={'executor':'gpt-6-astra high','status':'PASS','stored_search_source':{'template_id':source['template_id'],'source_kind':source['source_kind'],'confirmation_status':422,'body':body},
    'upload':{'http':201,'template_id':template['template_id'],'source_kind':'upload','complete':True,'unconfirmed_on_upload':True,'selection_unchanged_until_confirmation':True},
    'preview':{'url':url,'http':preview_code,'same_bytes':True,'sha256':hashlib.sha256(data).hexdigest()},
    'confirmation':confirmed,'saved_spec':saved,'etag':new_etag,'model_calls':0,'file_chooser_verified':False}
(OUT/'upload-and-source-checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print({'status':'PASS','stored_search_confirmation':422,'uploaded_template':template['template_id'],'preview_url':url,'spec_etag':new_etag})
