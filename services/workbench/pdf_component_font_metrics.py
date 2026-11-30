"""Separate source ink boxes from Word's advance boxes using measured source glyphs."""
from copy import deepcopy


def bind_metrics(binding,record):
    metrics={(m['source_id'],m['bold']):m for m in record.get('source_font_calibration',[])}
    if not metrics:return
    elements={e['id']:e for p in record['layout']['pages'] for e in p['elements']}
    for row in binding['components']+binding['furniture']:
        if 'style' not in row:continue
        sources=[elements[i] for i in row['source_ids']]
        selected=[metrics.get((e['id'],row['style'].get('bold',False))) for e in sources]
        if any(m is None for m in selected):raise ValueError('PDF_SOURCE_FONT_METRICS_MISSING')
        if row.get('field') in {'footer','exam_metrics','score_label','notice','section_heading'}:
            fragments=[]
            for source,m in zip(sources,selected,strict=True):
                size=m['inferred_font_size_pt'];text=source['text'];style=deepcopy(row['style'])
                style.update(font_size_pt=size,line_height_pt=size*1.2)
                gap=(source['bbox']['width']-m['reference_ink_width_at_12pt']*size/12)/max(1,len(text)-1)
                if abs(gap)>.35:raise ValueError('PDF_SOURCE_TRACKING_UNSUPPORTED')
                style['character_spacing_pt']=round(gap*20)/20
                box=deepcopy(source['bbox']);box.update(x=box['x']-1,y=box['y']-2,width=box['width']+2,height=box['height']+4)
                fragments.append({'bbox':box,'style':style,'text':text,
                    'source_ink_offset_pt':[m['reference_ink_offset_at_12pt'][0]*size/12,0]})
            row['public_source_fragments']=fragments


def text_rows(row,value):
    fragments=row.get('public_source_fragments')
    if not fragments:return [{**row,'text':value}]
    if ''.join(value.split())!=''.join(''.join(f['text'].split()) for f in fragments):
        # Changed public metadata must not reuse original fragments.
        return [{**row,'text':value}]
    return [{**row,**fragment,'id':row['id']+'/'+str(i)} for i,fragment in enumerate(fragments)]


def advance_frame(row):
    box=dict(row['bbox'])
    if row['style'].get('alignment','left')=='left':
        dx,dy=row.get('source_ink_offset_pt',[0,0])
        box['x']-=dx;box['y']-=dy
        box['width']+=2*row['style']['font_size_pt']+dx
        box['height']+=dy
    return box
