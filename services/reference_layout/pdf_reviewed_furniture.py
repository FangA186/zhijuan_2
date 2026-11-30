"""Keep only explicitly reviewed furniture components from a cleared scan.

A hash-bound manifest identifies every retained connected component. This does
not approve a paper or infer that unclassified residual ink is safe to publish.
"""
from io import BytesIO
import hashlib
import cv2
import numpy as np
from PIL import Image


def inventory(raw):
    a=np.asarray(Image.open(BytesIO(raw)).convert('L'));result={}
    for kind,mask in [('ink',a<150),('shade',(a>=150)&(a<242))]:
        count,labels,stats,_=cv2.connectedComponentsWithStats(mask.astype(np.uint8),8)
        result[kind]={'labels':labels,'components':[{'id':i,'bbox_px':[int(v) for v in stats[i,:4]],
            'area_px':int(stats[i,4])} for i in range(1,count)]}
    return a,result


def retain_reviewed(raw,manifest):
    if hashlib.sha256(raw).hexdigest()!=manifest.get('cleared_sha256'):
        raise ValueError('PDF_FURNITURE_REVIEW_SOURCE_CHANGED')
    a,parts=inventory(raw);keep=np.zeros_like(a,np.uint8)
    for kind in ['ink','shade']:
        expected=manifest.get(kind,[]);available={c['id']:c for c in parts[kind]['components']}
        if len({c['id'] for c in expected})!=len(expected):raise ValueError('PDF_FURNITURE_REVIEW_DUPLICATE')
        for component in expected:
            if available.get(component['id'])!=component:raise ValueError('PDF_FURNITURE_REVIEW_COMPONENT_CHANGED')
            keep[parts[kind]['labels']==component['id']]=255
    keep=cv2.dilate(keep,np.ones((3,3),np.uint8));out=np.full_like(a,255);out[keep>0]=a[keep>0]
    stream=BytesIO();Image.fromarray(out).save(stream,'PNG');return stream.getvalue()
