"""Bounded icon-prefix OCR geometry corrections; preserve original records and body text."""
import copy,json
from pathlib import Path
from services.workbench.plan_resume_guard import digest
root=Path(__file__).parent;original=json.loads((root/'yunnan-repair-state.json').read_text())['state']['reference_layout'];record=copy.deepcopy(original);changes=[]
rows=json.loads((root/'yunnan-targeted-ocr-corrections.json').read_text())
for correction in rows:
 page=next(p for p in record['layout']['pages'] if p['page']==correction['page'])
 element=next(e for e in page['elements'] if e['id']==correction['source_id']);before=copy.deepcopy(element)
 results=correction['result']['orientations'];assert len(results)==1 and results[0]['rotation']==0 and len(results[0]['text'])==1
 row=results[0]['text'][0];x,y,w,h=row['bbox'];left,top,right,bottom=correction['crop_bbox_pt'];width=right-left;height=bottom-top
 b={'x':left+x*width,'y':top+(1-y-h)*height,'width':w*width,'height':h*height}
 old=before['bbox'];assert b['x']>=old['x'] and b['x']+b['width']<=old['x']+old['width']+1
 assert b['y']>=old['y']-1 and b['y']+b['height']<=old['y']+old['height']+1
 element['bbox']=b
 if element['text'].startswith('9“'):element['text']=element['text'][1:]
 element['source_geometry_correction']={'method':'targeted_local_ocr_text_only_crop.v1','crop_sha256':correction['crop_sha256'],
  'original_pdf_sha256':correction['original_pdf_sha256'],'original_element_digest':digest(before),
  'original_bbox':before['bbox'],'original_text':before['text'],'preserved_body_text':True}
 changes.append({'source_id':element['id'],'before':before['bbox'],'after':b,'nontext_prefix_removed':before['text']!=element['text']})
split=json.loads((root/'yunnan-option-row-split.json').read_text())
page=next(p for p in record['layout']['pages'] if p['page']==4);old=next(e for e in page['elements'] if e['id']==split['source_id'])
import re
segments=re.split(r'\s+(?=B[.．、])',old['text']);assert len(segments)==2
ocr=split['result']['orientations'][0]['text'];assert len(ocr)==2
left,top,right,bottom=split['crop_bbox_pt'];new=[]
for label,text,row in zip('AB',segments,ocr,strict=True):
 assert row['text'].startswith(label+'.') and row['choice_letters'][0]['text']==label
 x,y,w,h=row['bbox'];e=copy.deepcopy(old);e['id']=old['id']+'-'+label;e['source_id']=e['id'];e['source_ids']=[e['id']]
 e['text']=text;e['bbox']={'x':left+x*(right-left),'y':top+(1-y-h)*(bottom-top),'width':w*(right-left),'height':h*(bottom-top)}
 e['source_geometry_correction']={'method':'targeted_local_ocr_option_row_split.v1','crop_sha256':split['crop_sha256'],
  'original_element_digest':digest(old),'parent_source_id':old['id'],'complete_original_text':old['text'],'option_label':label}
 new.append(e)
index=page['elements'].index(old);page['elements'][index:index+1]=new
changes.append({'source_id':old['id'],'split_ids':[e['id'] for e in new],'original_text_partition_complete':True})
record['source_geometry_corrections_digest']=digest(changes)
(root/'yunnan-component-source-record.json').write_text(json.dumps(record,ensure_ascii=False,indent=2))
(root/'yunnan-source-geometry-corrections.json').write_text(json.dumps(changes,ensure_ascii=False,indent=2))
print(changes)
