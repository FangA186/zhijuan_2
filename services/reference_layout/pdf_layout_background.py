"""Prepare source furniture previews with all old text/semantic figures removed.

Outputs remain REVIEW_REQUIRED. They are not approved student backgrounds until
all residual graphics have been classified and the actual preview inspected.
"""
from io import BytesIO
import hashlib
import cv2
import numpy as np
from PIL import Image
import pypdfium2 as pdfium


def cleared_backgrounds(pdf,layout,figure_boxes=(),scale=3):
    pages=[];reports=[]
    with pdfium.PdfDocument(pdf) as document:
        if len(document)!=len(layout['pages']):raise ValueError('PDF_BACKGROUND_SOURCE_PAGE_COUNT')
        for meta,page in zip(layout['pages'],document,strict=True):
            image=page.render(scale=scale).to_pil().convert('L');source=np.asarray(image)
            from .pdf_text_ink_mask import text_ink_mask
            mask,crossing=text_ink_mask(source,meta['elements'],scale)
            from .pdf_frame_ink_mask import protect_frame_dashes
            mask,protected_dashes=protect_frame_dashes(source,mask,scale)
            count=0
            def cover(b,pad):
                x0=max(0,round((b['x']-pad)*scale));y0=max(0,round((b['y']-pad)*scale))
                x1=min(image.width,round((b['x']+b['width']+pad)*scale));y1=min(image.height,round((b['y']+b['height']+pad)*scale))
                if x1<=x0 or y1<=y0:raise ValueError('PDF_BACKGROUND_MASK_INVALID')
                mask[y0:y1,x0:x1]=255
            for item in meta['elements']:
                if item.get('type')=='text' and item.get('bbox'):
                    count+=1
            for item in figure_boxes:
                if item['page']==meta['page']:cover(item['bbox'],1.0)
            # The original scanner mark is outside the paper's bottom content.
            brands=[e for e in meta['elements'] if '扫描全能王' in e.get('text','') and e['bbox']['y']>meta['page_size_pt']['height']*.94]
            for mark in brands:
                b=mark['bbox'];cover({'x':max(0,b['x']-38),'y':b['y']-4,
                    'width':min(135,meta['page_size_pt']['width']-max(0,b['x']-38)),
                    'height':meta['page_size_pt']['height']-(b['y']-4)},0)
            cleared=cv2.inpaint(source,mask,3,cv2.INPAINT_TELEA)
            for item in meta['elements']:
                if item.get('type')!='text' or not item.get('bbox'):continue
                b=item['bbox'];x0=max(0,round(b['x']*scale));y0=max(0,round(b['y']*scale));x1=min(image.width,round((b['x']+b['width'])*scale));y1=min(image.height,round((b['y']+b['height'])*scale))
                patch=source[y0:y1,x0:x1];gray=(patch>150)&(patch<242)
                corners=[source[max(0,cy-2):min(image.height,cy+3),max(0,cx-2):min(image.width,cx+3)] for cx,cy in [(x0-3,y0-3),(x1+3,y0-3),(x0-3,y1+3),(x1+3,y1+3)]]
                gray_corners=sum(150<float(np.median(c))<242 for c in corners if c.size)
                if patch.size and np.any(gray) and (np.count_nonzero(gray)>patch.size*.5 or gray_corners>=3):
                    value=int(np.median(patch[gray]));target=cleared[y0:y1,x0:x1];target[(target>150)|(mask[y0:y1,x0:x1]>0)]=value
            cleared[cleared>242]=255  # White scanner paper, not meaningful ink.
            stream=BytesIO();Image.fromarray(cleared).save(stream,'PNG');raw=stream.getvalue();pages.append(raw)
            reports.append({'page':meta['page'],'status':'REVIEW_REQUIRED','source_text_regions_removed':count,
                'source_pdf_sha256':hashlib.sha256(pdf).hexdigest(),'background_sha256':hashlib.sha256(raw).hexdigest(),
                'raster_size':list(image.size),'scale':scale,'mask_padding_pt':1.5,
                'publication_approved':False,'protected_frame_dash_components':protected_dashes,'crossing_ink_review_required':crossing,'semantic_figure_regions_removed':sum(b['page']==meta['page'] for b in figure_boxes)})
    return pages,reports
