"""Source-only candidate component map; never starts a model or changes database state."""
import json,re,statistics
from collections import defaultdict
from pathlib import Path
from services.workbench.plan_resume_guard import digest
from services.workbench.pdf_component_binding import compile_pdf_components
root=Path(__file__).parent;record=json.loads((root/'yunnan-component-source-record.json').read_text())
structure=json.loads((root/'yunnan-repair-state.json').read_text())['state']['structure']
items={e['id']:e for p in record['layout']['pages'] for e in p['elements']};used=set();components=[];furniture=[];exclusions=[];indices=defaultdict(int)
def units(text):return sum(.25 if c.isspace() else .5 if ord(c)<128 else 1 for c in text)
calibration=json.loads((root/'yunnan-source-font-calibration.json').read_text());record['source_font_calibration']=calibration
measured={(r['source_id'],r['bold']):r['inferred_font_size_pt'] for r in calibration}
page_fonts={}
for page in record['layout']['pages']:
 estimates=[measured[(e['id'],False)] for e in page['elements'] if e.get('text') and len(e['text'])>16 and 12<e['bbox']['height']<19 and e['bbox']['width']>150]
 page_fonts[page['page']]=round(statistics.median(estimates)*2)/2
def ids(page,nums):return [f'pdf-{page}-ocr-{n}' for n in nums]
def geometry(source_ids):
 rows=[items[i] for i in source_ids];x=min(e['bbox']['x'] for e in rows);y=min(e['bbox']['y'] for e in rows)
 right=max(e['bbox']['x']+e['bbox']['width'] for e in rows);bottom=max(e['bbox']['y']+e['bbox']['height'] for e in rows)
 return {'x':x-1,'y':y-2,'width':right-x+2,'height':bottom-y+4}
def style(source_ids,bold=False):
 rows=[items[i] for i in source_ids];height=max(e['bbox']['height'] for e in rows)
 text=''.join(e.get('text','') for e in rows);box=geometry(source_ids);size=page_fonts[rows[0]['page']]
 if height>18:
  size=statistics.median(measured[(e['id'],bold)] for e in rows)
 tops=sorted({round(e['bbox']['y'],1) for e in rows});steps=[b-a for a,b in zip(tops,tops[1:]) if b-a>5]
 return {'font_family':'宋体','font_size_pt':size,'line_height_pt':max(size,statistics.median(steps) if steps else size*1.2),'bold':bold,'alignment':'left','auto_script_spacing':False}
def fixed(source_ids,field,owner=None,bold=False):
 assert not used.intersection(source_ids);used.update(source_ids)
 row={'id':'f'+str(len(furniture)+1),'page':items[source_ids[0]]['page'],'source_ids':source_ids,
      'bbox':geometry(source_ids),'style':style(source_ids,bold),'field':field}
 if field in {'footer','exam_metrics','score_label'} or field=='notice':
  longest=max((items[i] for i in source_ids),key=lambda e:e['bbox']['width']);text=longest['text'];font=measured[(longest['id'],bold)]
  row['style'].update(font_size_pt=font,line_height_pt=font*1.2)
 if field in {'title','subject'}:row['style']['alignment']='center'
 if owner:row['owner']=owner
 furniture.append(row)
def add(source_id,owner,role='passage',label=None,path_prefix='prompt'):
 assert source_id not in used;used.add(source_id);key=(owner,path_prefix);index=indices[key];indices[key]+=1
 components.append({'id':'c'+str(len(components)+1),'page':items[source_id]['page'],'source_ids':[source_id],
  'owner':owner,'component_path':f'{path_prefix}/{index}','type':'text','bbox':geometry([source_id]),
  'style':style([source_id],role=='question_heading'),'semantic_role':role,'label_owner_id':label})
for page in record['layout']['pages']:
 for e in page['elements']:
  if e.get('type')!='text':continue
  compact=''.join(e.get('text','').split())
  if '扫描全能王' in compact or compact=='3亿人都在用的扫描App':
   exclusions.append({'source_id':e['id'],'reason':'scanner_watermark'});used.add(e['id'])
  elif compact.startswith('道德与法治试') and '共8页' in compact:fixed([e['id']],'footer')
for nums,field in [([1],'exam_notice'),([2],'title'),([3],'subject'),([4],'exam_metrics'),([5],'notice'),([6,7],'notice'),([8],'notice'),([9,10],'section_heading')]:fixed(ids(1,nums),field,bold=field in {'title','subject','section_heading'})
fixed(ids(5,[1]),'section_heading',bold=True)
choice_groups=defaultdict(list);current=None;expected=1
for page in record['layout']['pages'][:4]:
 for e in page['elements']:
  if e['id'] in used:continue
  main=re.match(r'^(\d{1,2})\s*[.．、]',e.get('text','').strip())
  if main and int(main[1])==expected:current=expected;expected+=1
  assert current is not None;choice_groups[current].append(e)
assert set(choice_groups)==set(range(1,25))
for number,rows in sorted(choice_groups.items()):
 headers={}
 for e in rows:
  if e.get('type')!='text':continue
  m=re.match(r'^\s*([A-D])[.．、]',e['text'])
  if m:assert m[1] not in headers;headers[m[1]]=e
 assert set(headers)==set('ABCD'),(number,headers)
 threshold=min(e['bbox']['y'] for e in headers.values());owner='q'+str(number)
 for e in sorted(rows,key=lambda e:(e['bbox']['y'],e['bbox']['x'])):
  if e.get('type')=='image':
   used.add(e['id']);key=(owner,'prompt');index=indices[key];indices[key]+=1;g=e['source_graphic_geometry']
   components.append({'id':'c'+str(len(components)+1),'page':e['page'],'source_ids':[e['id']],'owner':owner,
    'component_path':f'prompt/{index}','type':'asset','bbox':e['bbox'],'semantic_role':'diagram','label_owner_id':None,
    'diagram_kind':'mind_map','diagram_shape':{'node_count':g['node_count'],'blank_node_count':len(g['blank_indices']),'edges':g['edges']}})
   continue
  if e['text'].strip() in {'?','？'}:fixed([e['id']],'response_placeholder');continue
  m=re.match(r'^\s*([A-D])[.．、]',e['text'])
  if m:add(e['id'],owner,'option',path_prefix='option/'+m[1]);continue
  if e['bbox']['y']<threshold-1:
   main=e['id']==rows[0]['id'];add(e['id'],owner,'question_stem' if main else 'passage',owner if main else None)
  else:
   candidates=[(e['bbox']['y']-v['bbox']['y'],key) for key,v in headers.items() if v['bbox']['y']<=e['bbox']['y']+.5 and abs(v['bbox']['x']-e['bbox']['x'])<70]
   assert candidates,(number,e);add(e['id'],owner,'option',path_prefix='option/'+min(candidates)[1])
for n in range(2,31):add(ids(5,[n])[0],'mg_q25','question_heading' if n==2 else 'passage','q25' if n==2 else None)
for n in range(3):
 owner=f'q25_{n+1}';add(ids(5,[31+n])[0],owner,'question_stem',owner);add(ids(5,[34+n])[0],owner,'question_stem')
 fixed(ids(5,[37+n]),'score_label',owner)
for n in [40,41]:add(ids(5,[n])[0],'mg_q26','question_heading' if n==40 else 'passage','q26' if n==40 else None)
for n in range(42,47):add(ids(5,[n])[0],'q26_1','question_stem' if n==46 else 'passage','q26_1' if n==46 else None)
for n in range(1,8):add(ids(6,[n])[0],'q26_2','question_stem' if n==7 else 'passage','q26_2' if n==7 else None)
for n in range(8,19):add(ids(6,[n])[0],'q27','question_stem' if n==8 else 'passage','q27' if n==8 else None)
for n in [1,2,3]:add(ids(7,[n])[0],'mg_q28','question_heading' if n==1 else 'passage','q28' if n==1 else None)
for start,end,owner,last in [(4,20,'q28_1',19),(20,29,'q28_2',28)]:
 for n in range(start,end):add(ids(7,[n])[0],owner,'question_stem' if n==last else 'passage',owner if n==last else None)
for n in range(1,19):
 if n in [13,18]:fixed(ids(8,[n]),'score_label','q28_3')
 else:add(ids(8,[n])[0],'q28_3','question_stem' if n==3 else 'passage','q28_3' if n==3 else None)
assert used==set(items),(set(items)-used)
payload={'source_sha256':record['source_sha256'],'layout_version':record['version'],'structure_digest':digest(structure),
 'components':components,'furniture':furniture,'exclusions':exclusions}
(root/'yunnan-component-candidate.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2))
compiled=compile_pdf_components(record,structure,payload)
(root/'yunnan-component-compiled.json').write_text(json.dumps(compiled,ensure_ascii=False,indent=2))
print('COMPILED',len(components),'components',len(furniture),'furniture',len(exclusions),'scanner exclusions')
