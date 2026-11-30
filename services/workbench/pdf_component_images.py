"""Augment text inventories only with hash-verified, physically located PDF images."""
from copy import deepcopy
import hashlib,math
import pypdfium2 as pdfium
from .plan_resume_guard import digest


def image_inventory(record,bundle,pdf,store):
    result=deepcopy(record);assets={a['asset_id']:a for a in bundle.get('assets',[])}
    pages={p['page']:p for p in result['layout']['pages']};proofs=[];scans=[];watermarks=[]
    with pdfium.PdfDocument(pdf) as document:
        actual={i+1:[o.get_bounds() for o in page.get_objects() if o.type==3] for i,page in enumerate(document)}
        for segment in bundle.get('segments',[]):
            if segment.get('kind')!='image' or segment.get('visual_fallback') or not segment.get('bbox'):continue
            asset=assets.get(segment.get('asset_ref'));page=pages.get(segment.get('page'))
            if not asset or asset.get('role')!='embedded_image' or not page:raise ValueError('PDF_COMPONENT_IMAGE_SOURCE_MISSING')
            raw=store.read(asset['storage_key'])
            if hashlib.sha256(raw).hexdigest()!=asset.get('sha256'):raise ValueError('PDF_COMPONENT_IMAGE_HASH_CHANGED')
            coords=segment['bbox']
            if len(coords)!=4 or any(type(v) not in (int,float) or not math.isfinite(v) for v in coords):raise ValueError('PDF_COMPONENT_IMAGE_BOX_INVALID')
            x,y,w,h=coords;size=page['page_size_pt'];width,height=size['width'],size['height']
            box={'x':x*width,'y':y*height,'width':w*width,'height':h*height}
            expected=[box['x'],height-box['y']-box['height'],box['x']+box['width'],height-box['y']]
            matches=[r for r in actual[page['page']] if max(abs(a-b) for a,b in zip(r,expected,strict=True))<=.5]
            if len(matches)!=1:raise ValueError('PDF_COMPONENT_IMAGE_POSITION_UNPROVEN')
            proof={'source_id':segment['source_id'],'page':page['page'],'asset_id':asset['asset_id'],
                'source_image_sha256':asset['sha256'],'bbox':box,'actual_pdf_bounds':list(matches[0])}
            if w>=.85 and h>=.85 and any(e.get('source_method')=='local_pdf_ocr' for e in page['elements']):
                scans.append(proof);continue
            brands=[e for e in page['elements'] if '扫描全能王' in e.get('text','') and e['bbox']['y']>=height*.94]
            scanner=(y>=.94 and x>=.75 and w<=.08 and h<=.06 and any(
                abs(box['x']+box['width']-e['bbox']['x'])<12 for e in brands))
            if scanner:watermarks.append(proof);continue
            identifier=segment['source_id']
            if any(e['id']==identifier for p in pages.values() for e in p['elements']):raise ValueError('PDF_COMPONENT_IMAGE_ID_COLLISION')
            page['elements'].append({'id':identifier,'source_id':identifier,'source_ids':[identifier],
                'page':page['page'],'type':'image','role':'unknown','bbox':box,'source_image':proof,
                'confidence':1,'handwriting_status':'unknown','source_method':'pdf_image_object'})
            proofs.append(proof)
    result['source_image_inventory_digest']=digest({'images':proofs,'page_rasters':scans,'scanner_marks':watermarks})
    return result,{'images':proofs,'page_rasters':scans,'scanner_marks':watermarks}


def source_flowchart_regions(record,pdf,recipes):
    from services.reference_layout.pdf_flowchart_source import flowchart_source
    result=deepcopy(record);proofs=[]
    for recipe in recipes:
        if set(recipe)!={'id','page','bbox','source_ids','owner'}:raise ValueError('PDF_FLOWCHART_REGION_FIELDS')
        page=next((p for p in result['layout']['pages'] if p['page']==recipe['page']),None)
        if page is None:raise ValueError('PDF_FLOWCHART_PAGE_INVALID')
        source=[e for e in page['elements'] if e['id'] in recipe['source_ids']]
        if len(source)!=len(recipe['source_ids']) or not source or any(e['type']!='text' for e in source):raise ValueError('PDF_FLOWCHART_TEXT_COVERAGE')
        b=recipe['bbox']
        for e in page['elements']:
            box=e.get('bbox') or {};cx=box.get('x',-100)+box.get('width',0)/2;cy=box.get('y',-100)+box.get('height',0)/2
            if b['x']<=cx<=b['x']+b['width'] and b['y']<=cy<=b['y']+b['height'] and e not in source:raise ValueError('PDF_FLOWCHART_REGION_UNCLASSIFIED_CONTENT')
        geometry=flowchart_source(pdf,recipe['page'],b,source)
        proof={'recipe':deepcopy(recipe),'source_element_digest':digest(source),'geometry':geometry,
            'original_pdf_sha256':hashlib.sha256(pdf).hexdigest()}
        element={'id':recipe['id'],'source_id':recipe['id'],'source_ids':[recipe['id']],
            'page':recipe['page'],'type':'image','role':'unknown','bbox':deepcopy(b),'source_method':'verified_source_flowchart_region',
            'source_graphic_geometry':geometry,'source_region_proof':proof,'source_owner':recipe['owner']}
        first=min(page['elements'].index(e) for e in source)
        page['elements']=[e for e in page['elements'] if e not in source];page['elements'].insert(first,element);proofs.append(proof)
    result['source_region_inventory_digest']=digest(proofs)
    return result,proofs
