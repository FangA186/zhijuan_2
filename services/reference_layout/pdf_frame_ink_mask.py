"""Preserve small dashed strokes on a source-proven stadium outline.

This only changes the removal mask. Resulting backgrounds still require residual
content and visual review; text or arbitrary residual components are not approved.
"""
import cv2
import numpy as np


def _distance(points,box):
    x,y,w,h,r=box
    q=np.abs(points-np.array([x+w/2,y+h/2]))-np.array([w/2-r,h/2-r])
    return np.abs(np.hypot(np.maximum(q[:,0],0),np.maximum(q[:,1],0))+np.minimum(np.maximum(q[:,0],q[:,1]),0)-r)


def protect_frame_dashes(source,mask,scale):
    visible=((source<150)&(mask==0)).astype(np.uint8)
    count,_,stats,centers=cv2.connectedComponentsWithStats(visible,8)
    candidates=[i for i in range(1,count) if 3<=stats[i,4] and max(stats[i,2:4])<=6*scale]
    if not 12<=len(candidates)<=2000:return mask,0
    points=centers[candidates];remaining=set(range(len(points)));frames=[]
    while remaining:
        seed=remaining.pop();group=[seed];todo=[seed]
        while todo:
            i=todo.pop();near=[j for j in remaining if np.linalg.norm(points[i]-points[j])<=15*scale]
            remaining.difference_update(near);todo.extend(near);group.extend(near)
        if len(group)<12:continue
        selected=points[group];left,top=np.min(selected,axis=0);right,bottom=np.max(selected,axis=0);w,h=right-left,bottom-top
        if w<80*scale or h<20*scale or w<2*h:continue
        # A wavy dashed stroke oscillates around its centerline. Extrema are
        # not the centerline rectangle; fit its vertical inset explicitly.
        boxes=[(left,top+inset*scale,w,h-2*inset*scale,(h-2*inset*scale)*f)
            for inset in [0,1,2,3] for f in [.15,.2,.25,.3,.35,.4,.45,.5]]
        box=min(boxes,key=lambda b:float(np.mean(_distance(selected,b))))
        if np.mean(_distance(selected,box)<=4*scale)<.95:continue
        middle=np.abs(selected[:,1]-(top+bottom)/2)<h*.25
        if np.count_nonzero(middle&(selected[:,0]<left+h*.35))<2 or np.count_nonzero(middle&(selected[:,0]>right-h*.35))<2:continue
        frames.append(box)
    if not frames:return mask,0
    count,labels,stats,centers=cv2.connectedComponentsWithStats((source<150).astype(np.uint8),8)
    restore=np.zeros(count,np.uint8);found=0
    for i in range(1,count):
        x,y,w,h,area=(int(v) for v in stats[i])
        if max(w,h)>6*scale or min(w,h)>3*scale or area<3:continue
        if any(_distance(centers[i:i+1],box)[0]<=4*scale for box in frames):restore[i]=255;found+=1
    protected=cv2.dilate(restore[labels],np.ones((3,3),np.uint8));result=mask.copy();result[protected>0]=0
    return result,found
