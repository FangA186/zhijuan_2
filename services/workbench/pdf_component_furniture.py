"""Finite public PDF metadata and explicit non-question source exclusions."""
from copy import deepcopy
import re

NOTICES=('注意事项：','考试结束后，请将试题卷和答题卡一并交回。',
    '本卷为试题卷。考生必须在答题卡上解题作答。答案应书写在答题卡的相应位置上，在试题卷、草稿纸上作答无效。',
    '考生必须在答题卡上解题作答。答案应书写在答题卡的相应位置上，在试题卷、草稿纸上作答无效。')


def _proof(text,field,structure,page_count,owner=None):
    compact=''.join(text.split())
    if field=='score_label':
        from .pdf_component_scores import SCORE,scores_for_structure
        from decimal import Decimal
        match=SCORE.fullmatch(compact);scores=scores_for_structure(structure)
        if match and owner in scores:
            score=int(Decimal(match[1])*100)
            if 0<score<=scores[owner]:return {'owner':owner,'score_x100':score}
    if field=='title':
        title=''.join(str(structure.get('header',{}).get('title','')).split())
        if len(compact)>=6 and compact in title:return {}
    if field=='subject' and compact in {'道德与法治','道德与法治试题卷','语文','数学'}:return {}
    if field=='exam_metrics':
        metrics=re.fullmatch(r'[（(]全卷共?([两一二三四五六七八九十\d]+)个?大题[，,]共?(\d+)个?小题[，,]共(\d+)页[；;，,]满分(\d+)分[，,]考试用时(\d+)分钟[）)]',compact)
        if metrics:
            names=dict(zip('一二三四五六七八九十',range(1,11)));names['两']=2
            sections=int(metrics[1]) if metrics[1].isdigit() else names.get(metrics[1])
            header=structure.get('header') or {}
            if (sections==len(structure['sections']) and int(metrics[2])==sum(len(s['questions']) for s in structure['sections'])
                    and int(metrics[3]) in {page_count,page_count*2} and int(metrics[4])*100==header.get('total_score_x100')
                    and int(metrics[5])==header.get('duration_minutes')):return {'logical_total':int(metrics[3])}
    if field=='notice' and re.sub(r'^\d+[.．、]','',compact).replace('试题卷','试卷') in {n.replace('试题卷','试卷') for n in NOTICES}:
        return {'notice':re.sub(r'^\d+[.．、]','',compact),'prefix':compact[:2] if re.match(r'^\d[.．、]',compact) else ''}
    if field=='footer':
        match=re.fullmatch(r'道德与法治试(?:题)?卷[·•・]?第(\d{1,2})页[（(]?共(\d{1,2})页[）)]?',compact)
        if match and 1<=int(match[1])<=int(match[2]) and int(match[2]) in {page_count,2*page_count}:
            return {'logical_page':int(match[1]),'logical_total':int(match[2])}
    if field=='response_placeholder' and compact in {'？','?'}:return {'placeholder':compact}
    if field=='exam_notice' and compact=='机密★考试结束前':return {}
    if field=='section_heading':
        from .pdf_component_section import section_caption
        proof=section_caption(compact,structure)
        if proof:return proof
    raise ValueError('PDF_PUBLIC_METADATA_SOURCE_UNPROVEN')


def compile_furniture(rows,exclusions,pages,elements,used,structure):
    from .pdf_component_binding import _box,_style
    furniture=[];excluded=[];ids=set()
    for raw in rows:
        expected={'id','page','source_ids','bbox','style','field'}|({'owner'} if raw.get('field')=='score_label' else set())
        if set(raw)!=expected:raise ValueError('PDF_FURNITURE_FIELDS_INVALID')
        row=deepcopy(raw);page=pages.get(row['page'])
        if page is None or row['id'] in ids:raise ValueError('PDF_FURNITURE_ID_INVALID')
        ids.add(row['id']);_box(row['bbox'],page);_style(row['style'])
        sources=[]
        if not row['source_ids']:raise ValueError('PDF_FURNITURE_SOURCE_REQUIRED')
        for sid in row['source_ids']:
            if sid not in elements or sid in used or elements[sid][0]['page']!=page['page']:raise ValueError('PDF_FURNITURE_SOURCE_CHANGED')
            used.add(sid);sources.append(elements[sid][1])
        box=row['bbox'];x=min(e['bbox']['x'] for e in sources);y=min(e['bbox']['y'] for e in sources)
        right=max(e['bbox']['x']+e['bbox']['width'] for e in sources);bottom=max(e['bbox']['y']+e['bbox']['height'] for e in sources)
        if abs(box['x']-x)>3 or abs(box['y']-y)>5 or abs(box['width']-(right-x))>6 or abs(box['height']-(bottom-y))>10:raise ValueError('PDF_FURNITURE_SOURCE_GEOMETRY_CHANGED')
        text=''.join(e.get('text','') for e in sources)
        row['proof']=_proof(text,row['field'],structure,len(pages),row.get('owner'))
        if row['field'] in {'notice','section_heading'}:
            row['proof']['source_lines']=[e.get('text','') for e in sources]
        # Only finite, validated public furniture may retain source typography.
        if row['field'] in {'footer','exam_metrics','score_label'}:
            row['proof']['source_caption']=text
        from .pdf_metadata_frames import centered_header_frame
        row=centered_header_frame(row,sources,page);furniture.append(row)
    for row in exclusions:
        if set(row)!={'source_id','reason'} or row['source_id'] not in elements or row['source_id'] in used:raise ValueError('PDF_EXCLUSION_INVALID')
        e=elements[row['source_id']][1];text=''.join(e.get('text','').split())
        if row['reason']!='scanner_watermark' or not re.fullmatch(r'(CS扫描全能王|扫描全能王|CS|3亿人都在用的扫描App|扫描App)',text):raise ValueError('PDF_SOURCE_CONTENT_CANNOT_BE_OMITTED')
        page=elements[row['source_id']][0];box=e.get('bbox') or {}
        if box.get('y',0)<page['page_size_pt']['height']*.94 or box.get('x',0)<page['page_size_pt']['width']*.7:raise ValueError('PDF_SCANNER_EXCLUSION_POSITION_UNPROVEN')
        used.add(row['source_id']);excluded.append(deepcopy(row))
    return furniture,excluded
