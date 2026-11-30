"""Recover centered header containers from source whitespace, without shrinking type."""
from copy import deepcopy


def centered_header_frame(row,sources,page):
    if row['field'] not in {'title','subject'} or row['style'].get('alignment')!='center':return row
    size=page['page_size_pt'];box=row['bbox'];center=box['x']+box['width']/2
    if box['y']+box['height']>size['height']*.25:return row
    elements=[e for e in page['elements'] if e.get('bbox') and e.get('type')=='text']
    content_left=min(e['bbox']['x'] for e in elements);content_right=max(e['bbox']['x']+e['bbox']['width'] for e in elements)
    middle=(content_left+content_right)/2
    candidates=[(14,size['width']-14,size['width']/2),
        (content_left,middle,(content_left+middle)/2),(middle,content_right,(middle+content_right)/2)]
    regions=[(left,right) for left,right,anchor in candidates if abs(center-anchor)<=8]
    if len(regions)!=1:return row
    left,right=regions[0];owned={e['id'] for e in sources}
    for e in page['elements']:
        if e['id'] in owned or not e.get('bbox'):continue
        b=e['bbox']
        if b['y']>=box['y']+box['height'] or b['y']+b['height']<=box['y']:continue
        if b['x']+b['width']<=center:left=max(left,b['x']+b['width']+4)
        elif b['x']>=center:right=min(right,b['x']-4)
        else:return row
    half=min(center-left,right-center)
    if half*2<=box['width']:return row
    result=deepcopy(row);result['bbox']={**box,'x':center-half,'width':2*half}
    result['container_proof']={'method':'centered_header_whitespace.v1','source_ink_bbox':deepcopy(box),
        'preserved_center_x':center,'source_free_band':[left,right],'font_size_preserved':True}
    return result
