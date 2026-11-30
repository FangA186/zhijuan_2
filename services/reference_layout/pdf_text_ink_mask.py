"""Mask text-connected ink inside OCR boxes without erasing crossing form rules.

Crossing components are returned for explicit residual review; they are never a
certificate that an unknown component is safe furniture.
"""
import cv2
import numpy as np


def text_ink_mask(source,elements,scale,pad=1.5):
    count,labels,stats,_=cv2.connectedComponentsWithStats((source<150).astype(np.uint8),8)
    selected=set();crossing=set();height,width=source.shape
    for element in elements:
        if element.get('type')!='text' or not element.get('bbox'):continue
        b=element['bbox'];x0=max(0,round((b['x']-pad)*scale));y0=max(0,round((b['y']-pad)*scale))
        x1=min(width,round((b['x']+b['width']+pad)*scale));y1=min(height,round((b['y']+b['height']+pad)*scale))
        for n in np.unique(labels[y0:y1,x0:x1]):
            if not n:continue
            x,y,w,h,area=(int(v) for v in stats[n])
            if x>=x0 and y>=y0 and x+w<=x1 and y+h<=y1:selected.add(int(n))
            else:crossing.add(int(n))
    lookup=np.zeros(count,np.uint8)
    for n in selected:lookup[n]=255
    mask=cv2.dilate(lookup[labels],np.ones((3,3),np.uint8))
    unresolved=[{'bbox_px':[int(v) for v in stats[n][:4]],'area_px':int(stats[n][4])} for n in sorted(crossing-selected)]
    return mask,unresolved
