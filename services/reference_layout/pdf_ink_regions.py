"""Expose source ink outside OCR boxes; never silently classify it as decoration."""
from io import BytesIO
import hashlib
import cv2
import numpy as np
from PIL import Image,ImageDraw
import pypdfium2 as pdfium


def source_ink_regions(pdf,layout,scale=3):
    result=[];debug=[]
    with pdfium.PdfDocument(pdf) as document:
        if len(document)!=len(layout['pages']):raise ValueError('PDF_SOURCE_INK_PAGE_COUNT')
        for meta,page in zip(layout['pages'],document,strict=True):
            size=meta['page_size_pt'];width,height=page.get_size()
            if max(abs(width-size['width']),abs(height-size['height']))>.5:raise ValueError('PDF_SOURCE_INK_PAGE_SIZE')
            im=page.render(scale=scale).to_pil().convert('L');draw=ImageDraw.Draw(im)
            for element in meta['elements']:
                b=element.get('bbox')
                if not b or element.get('type')!='text':continue
                pad=1.5
                draw.rectangle(((b['x']-pad)*scale,(b['y']-pad)*scale,
                    (b['x']+b['width']+pad)*scale,(b['y']+b['height']+pad)*scale),fill=255)
            binary=(np.asarray(im)<150).astype(np.uint8)*255
            count,labels,stats,_=cv2.connectedComponentsWithStats(binary,8)
            regions=[]
            for i in range(1,count):
                x,y,w,h,area=(int(v) for v in stats[i])
                if area<8:continue  # Record speckle threshold; not a content coverage approval.
                mask=(labels[y:y+h,x:x+w]==i).astype(np.uint8)*255
                contours,hierarchy=cv2.findContours(mask,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
                paths=[]
                for n,contour in enumerate(contours):
                    points=cv2.approxPolyDP(contour,.6,True).reshape(-1,2)
                    paths.append({'parent':int(hierarchy[0,n,3]),'points':[[round((x+float(px))/scale,3),round((y+float(py))/scale,3)] for px,py in points]})
                regions.append({'id':f"pdf-{meta['page']}-ink-{i}",'page':meta['page'],
                    'bbox':{'x':x/scale,'y':y/scale,'width':w/scale,'height':h/scale},
                    'area_px':area,'density':area/(w*h),'paths':paths,'classification':'UNREVIEWED'})
            out=BytesIO();Image.fromarray(255-binary).save(out,'PNG');raw=out.getvalue();debug.append(raw)
            result.append({'page':meta['page'],'source_page_ink_sha256':hashlib.sha256(raw).hexdigest(),
                'scale':scale,'ocr_mask_padding_pt':1.5,'speckle_min_pixels':8,'regions':regions})
    return result,debug
