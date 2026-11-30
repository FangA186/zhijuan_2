"""Recover only a horizontal boxed chain's geometry, never its source wording."""
from io import BytesIO
import hashlib
import cv2
import numpy as np
from PIL import ImageDraw
import pypdfium2 as pdfium


def flowchart_source(pdf,page,box,text_elements):
    scale=3
    with pdfium.PdfDocument(pdf) as doc:
        image=doc[page-1].render(scale=scale).to_pil().convert('L')
    draw=ImageDraw.Draw(image)
    for e in text_elements:
        b=e['bbox'];draw.rectangle(((b['x']-1)*scale,(b['y']-1)*scale,(b['x']+b['width']+1)*scale,(b['y']+b['height']+1)*scale),fill=255)
    region=(round(box['x']*scale),round(box['y']*scale),round((box['x']+box['width'])*scale),round((box['y']+box['height'])*scale))
    cropped=image.crop(region);mask=(np.asarray(cropped)<150).astype(np.uint8)*255
    contours,hierarchy=cv2.findContours(mask,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE);nodes=[];arrows=[]
    if hierarchy is None:raise ValueError('PDF_FLOWCHART_SOURCE_GEOMETRY_MISSING')
    for i,contour in enumerate(contours):
        if hierarchy[0,i,3]!=-1:continue
        x,y,w,h=cv2.boundingRect(contour);child=int(hierarchy[0,i,2]);area=cv2.contourArea(contour)
        b={'x':x/scale,'y':y/scale,'width':w/scale,'height':h/scale}
        if w>=30*scale and h>=20*scale and child>=0 and cv2.contourArea(contours[child])>=area*.7:nodes.append(b)
        elif w>=8*scale and h>=4*scale:arrows.append(b)
    nodes.sort(key=lambda b:b['x']);arrows.sort(key=lambda b:b['x'])
    if not 2<=len(nodes)<=5 or len(arrows)!=len(nodes)-1:raise ValueError('PDF_FLOWCHART_SOURCE_TOPOLOGY_UNPROVEN')
    for a,left,right in zip(arrows,nodes[:-1],nodes[1:],strict=True):
        if a['x']<left['x']+left['width']-.5 or a['x']+a['width']>right['x']+.5:raise ValueError('PDF_FLOWCHART_SOURCE_EDGE_UNPROVEN')
        if abs(left['y']+left['height']/2-right['y']-right['height']/2)>3:raise ValueError('PDF_FLOWCHART_SOURCE_ALIGNMENT_UNPROVEN')
        x,y,w,h=(round(a[k]*scale) for k in ('x','y','width','height'));pixels=mask[y:y+h,x:x+w]>0
        spans=[int(np.flatnonzero(pixels[:,i])[-1]-np.flatnonzero(pixels[:,i])[0]+1) if pixels[:,i].any() else 0 for i in range(w)]
        if np.median(spans[-max(2,w//10):])>max(spans)*.5 or np.median(spans[:max(2,w//5)])<max(spans)*.3:raise ValueError('PDF_FLOWCHART_SOURCE_ARROW_DIRECTION_UNPROVEN')
    blank=[];counts=[0]*len(nodes)
    for e in text_elements:
        b=e['bbox'];local={'x':b['x']-box['x'],'y':b['y']-box['y'],'width':b['width'],'height':b['height']}
        matches=[i for i,n in enumerate(nodes) if local['x']>=n['x']-1 and local['y']>=n['y']-1
            and local['x']+local['width']<=n['x']+n['width']+1 and local['y']+local['height']<=n['y']+n['height']+1]
        if len(matches)!=1:raise ValueError('PDF_FLOWCHART_SOURCE_TEXT_OWNER_UNPROVEN')
        counts[matches[0]]+=1
        if e['text'].strip() in {'?','？'}:blank.append(matches[0])
    if any(n==0 for n in counts) or len(set(blank))!=len(blank):raise ValueError('PDF_FLOWCHART_SOURCE_NODE_CONTENT_UNPROVEN')
    output=BytesIO();cropped.save(output,'PNG')
    return {'kind':'horizontal_mind_map','nodes':nodes,'arrows':arrows,'blank_indices':blank,
        'node_count':len(nodes),'edges':[[i,i+1] for i in range(len(nodes)-1)],
        'geometry_ink_sha256':hashlib.sha256(output.getvalue()).hexdigest(),'text_region_counts':counts}
