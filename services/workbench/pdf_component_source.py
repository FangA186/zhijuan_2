"""Read hash-verified primary PDF and derive bounded OCR geometry corrections."""
from copy import deepcopy
from io import BytesIO
import hashlib,re,math
import pypdfium2 as pdfium
from .plan_resume_guard import digest


def read_pdf_source(session,bundle,store):
    from .upload_source_purposes import primary_original_assets
    originals=primary_original_assets(bundle)
    if len(originals)!=1 or originals[0].get('media_type')!='application/pdf':raise ValueError('PDF_PRIMARY_SOURCE_REQUIRED')
    asset=originals[0];raw=store.read(asset['storage_key'])
    if hashlib.sha256(raw).hexdigest()!=asset['sha256']:raise ValueError('PDF_PRIMARY_SOURCE_HASH_CHANGED')
    record=deepcopy(session['state'].get('reference_layout') or {})
    if record.get('source_sha256')!=(bundle.get('reference_layout') or {}).get('source_sha256'):raise ValueError('PDF_LAYOUT_SOURCE_CHANGED')
    return record,raw


def derive_text_geometry(record,pdf,recipes,*,recognize=None):
    if recognize is None:
        from services.reference_layout.image_vision import _run
        recognize=lambda raw:_run(raw,60,single_orientation=True)
    if not isinstance(recipes,list) or len(recipes)>32:raise ValueError('PDF_SOURCE_CORRECTION_LIMIT')
    result=deepcopy(record);audit=[];seen=set()
    with pdfium.PdfDocument(pdf) as document:
        for recipe in recipes:
            if set(recipe)!={'source_id','method','crop_bbox_pt'} or recipe['source_id'] in seen:raise ValueError('PDF_SOURCE_CORRECTION_FIELDS')
            seen.add(recipe['source_id']);matches=[(p,e) for p in result['layout']['pages'] for e in p['elements'] if e['id']==recipe['source_id']]
            if len(matches)!=1:raise ValueError('PDF_SOURCE_CORRECTION_ID')
            page,old=matches[0];b=old['bbox'];box=recipe['crop_bbox_pt']
            if len(box)!=4 or any(type(v) not in (int,float) or not math.isfinite(v) for v in box):raise ValueError('PDF_SOURCE_CORRECTION_CROP')
            left,top,right,bottom=box
            if (left<b['x']-2 or top<b['y']-3 or right>b['x']+b['width']+2 or bottom>b['y']+b['height']+3
                    or right-left<=0 or bottom-top<=0 or abs(right-(b['x']+b['width']))>2):raise ValueError('PDF_SOURCE_CORRECTION_CROP')
            image=document[page['page']-1].render(scale=3).to_pil().crop(tuple(round(v*3) for v in box))
            stream=BytesIO();image.save(stream,'PNG');raw=stream.getvalue();ocr=recognize(raw)
            orientations=ocr.get('orientations') or []
            if len(orientations)!=1 or orientations[0].get('rotation')!=0:raise ValueError('PDF_SOURCE_CORRECTION_OCR_UNAVAILABLE')
            rows=orientations[0].get('text') or [];changed=[]
            def replace(row,text,identifier):
                x,y,w,h=row['bbox'];e=deepcopy(old);e.update(id=identifier,source_id=identifier,source_ids=[identifier],text=text)
                e['bbox']={'x':left+x*(right-left),'y':top+(1-y-h)*(bottom-top),'width':w*(right-left),'height':h*(bottom-top)}
                new=e['bbox']
                if (new['x']<b['x']-2 or new['y']<b['y']-3 or new['x']+new['width']>b['x']+b['width']+2
                        or new['y']+new['height']>b['y']+b['height']+3 or min(new['width'],new['height'])<=0):raise ValueError('PDF_SOURCE_CORRECTION_OUTSIDE_ORIGINAL')
                changed.append(e)
            if recipe['method']=='nontext_prefix':
                if len(rows)!=1 or left-b['x']>32:raise ValueError('PDF_SOURCE_PREFIX_CORRECTION_UNPROVEN')
                text=old['text'][1:] if old['text'].startswith('9“') else old['text']
                key=''.join(text.split())[:8];actual=''.join(rows[0]['text'].split())
                if not actual.startswith(key):raise ValueError('PDF_SOURCE_CORRECTION_BODY_CHANGED')
                replace(rows[0],text,old['id'])
            elif recipe['method']=='option_row_split':
                parts=re.split(r'\s+(?=[A-D][.．、])',old['text'])
                labels=[p[0] for p in parts]
                if not 2<=len(parts)<=4 or len(rows)!=len(parts) or any(labels[i+1]!=chr(ord(v)+1) for i,v in enumerate(labels[:-1])):raise ValueError('PDF_SOURCE_OPTION_SPLIT_UNPROVEN')
                for label,text,row in zip(labels,parts,rows,strict=True):
                    if not row['text'].startswith(label+'.') or not any(c['text']==label for c in row.get('choice_letters',[])):raise ValueError('PDF_SOURCE_OPTION_SPLIT_UNPROVEN')
                    replace(row,text,old['id']+'-'+label)
            else:raise ValueError('PDF_SOURCE_CORRECTION_METHOD')
            proof={'recipe':deepcopy(recipe),'original_element_digest':digest(old),'crop_sha256':hashlib.sha256(raw).hexdigest(),
                'original_pdf_sha256':hashlib.sha256(pdf).hexdigest(),'local_ocr_result_digest':digest(ocr),
                'replacement_ids':[e['id'] for e in changed],'original_text':old['text']}
            for e in changed:e['source_geometry_correction']=proof
            index=page['elements'].index(old);page['elements'][index:index+1]=changed;audit.append(proof)
    result['source_geometry_corrections_digest']=digest(audit)
    return result,audit
