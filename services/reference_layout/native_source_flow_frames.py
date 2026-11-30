"""Frozen XML occurrence geometry and strict source-crop PDF frame normalization."""
from lxml import etree as ET
from .native_linebox_probe import package
from .native_model import NS,q


def frame_facts(source,candidate,ids):
    _,left=package(source);_,right=package(candidate)
    def inventory(root):
        rows=[]
        for pid,paragraph in zip(ids,root.findall('.//w:p',NS),strict=True):
            for frame in paragraph.xpath('.//*[local-name()="inline" or local-name()="anchor"]'):
                if next(frame.iterancestors(q('p')),None) is not paragraph:continue
                children=[e for e in frame if ET.QName(e).localname not in {'docPr','cNvGraphicFramePr','graphic'}]
                signature=(frame.tag,dict(frame.attrib),[(e.tag,dict(e.attrib),e.text) for child in children for e in child.iter()])
                rows.append((pid,signature,frame))
        return rows
    a,b=inventory(left),inventory(right)
    if [(pid,sig) for pid,sig,_ in a]!=[(pid,sig) for pid,sig,_ in b]:
        raise ValueError('NATIVE_SOURCE_FLOW_FROZEN_FRAME_CHANGED')
    for (_,_,source_frame),(_,_,actual_frame) in zip(a,b,strict=True):
        transforms=lambda frame:[[(n.tag,dict(n.attrib),n.text) for n in x.iter()] for x in frame.xpath('.//a:xfrm',namespaces=NS)]
        if transforms(source_frame)!=transforms(actual_frame):raise ValueError('NATIVE_SOURCE_FLOW_PICTURE_TRANSFORM_CHANGED')
        source_crops=source_frame.xpath('.//a:srcRect',namespaces=NS)
        actual_crops=actual_frame.xpath('.//a:srcRect',namespaces=NS)
        if len(source_crops)!=len(actual_crops) or any(any(int(v)!=0 for v in crop.attrib.values()) for crop in actual_crops):
            raise ValueError('NATIVE_SOURCE_FLOW_FRESH_CROP_INVALID')
    crops=[];frames=[]
    for pid,_,frame in a:
        extent=next((e for e in frame if ET.QName(e).localname=='extent'),None)
        if extent is None:raise ValueError('NATIVE_SOURCE_FLOW_FRAME_EXTENT_MISSING')
        frames.append({'paragraph_id':pid,'frame_points':[float(extent.get('cx'))/12700,float(extent.get('cy'))/12700]})
        for crop in frame.xpath('.//a:srcRect',namespaces=NS):
            values={key:int(crop.get(key,'0'))/100000 for key in ('l','r','t','b')}
            if not any(values.values()):continue
            width,height=float(extent.get('cx'))/12700,float(extent.get('cy'))/12700
            if values['l']+values['r']>=1 or values['t']+values['b']>=1:
                raise ValueError('NATIVE_SOURCE_FLOW_FRAME_CROP_INVALID')
            crops.append({'paragraph_id':pid,'source_crop':values,'frame_points':[width,height]})
    counts={}
    for pid,_,_ in a:counts[pid]=counts.get(pid,0)+1
    return {'verified_occurrences':len(a),'all_geometry_identical':True,'occurrences_by_paragraph':counts,'source_crops':crops,'source_frames':frames}


def corrected_crop_bounds(bounds,crops,actuals):
    left,bottom,right,top=bounds;width,height=right-left,top-bottom;matches=[]
    for record in crops:
        crop=record['source_crop'];fw,fh=record['frame_points']
        if abs(width*(1-crop['l']-crop['r'])-fw)>.1 or abs(height*(1-crop['t']-crop['b'])-fh)>.1:continue
        visible=[left+width*crop['l'],bottom+height*crop['b'],right-width*crop['r'],top-height*crop['t']]
        targets=[i for i,box in enumerate(actuals) if abs(box[0]-visible[0])<.15 and abs(box[2]-visible[2])<.15
                 and abs((box[3]-box[1])-(visible[3]-visible[1]))<.15]
        if len(targets)==1:matches.append((visible,targets[0],record))
    return matches[0] if len(matches)==1 else None
