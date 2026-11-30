"""Server-owned PDF source derivation and immutable reviewed furniture storage."""
import hashlib
from uuid import uuid5,NAMESPACE_URL
from .plan_resume_guard import digest
from .pdf_component_source import read_pdf_source,derive_text_geometry
from .pdf_component_images import source_flowchart_regions
from .pdf_component_binding import compile_pdf_components
from services.template_search.storage import TemplateFileStore


def prepare_pdf_components(session,bundle,candidate,corrections,flowcharts,furniture,*,store=None):
    store=store or TemplateFileStore();original,pdf=read_pdf_source(session,bundle,store)
    record,audit=derive_text_geometry(original,pdf,corrections)
    record,regions=source_flowchart_regions(record,pdf,flowcharts)
    from services.reference_layout.pdf_source_font_calibration import calibrate_source_fonts
    record['source_font_calibration']=calibrate_source_fonts(record)
    binding=compile_pdf_components(record,session['state']['structure'],candidate)
    from services.reference_layout.pdf_layout_background import cleared_backgrounds
    from services.reference_layout.pdf_reviewed_furniture import retain_reviewed
    figures=[{'page':p['page'],'bbox':e['bbox']} for p in record['layout']['pages'] for e in p['elements'] if e.get('type')=='image']
    images,reports=cleared_backgrounds(pdf,record['layout'],figures)
    if [m['page'] for m in furniture]!=[p['page'] for p in binding['pages']]:raise ValueError('PDF_FURNITURE_REVIEW_INCOMPLETE')
    backgrounds=[]
    for raw,manifest in zip(images,furniture,strict=True):
        png=retain_reviewed(raw,manifest);sha=hashlib.sha256(png).hexdigest()
        if sha!=manifest.get('retained_sha256'):raise ValueError('PDF_FURNITURE_REVIEW_CHANGED')
        asset=store.save(session['state']['structure']['template_id'],f"furniture-{manifest['page']}.png",png,
            asset_id=str(uuid5(NAMESPACE_URL,'zhijuan:pdf-furniture:'+sha)))
        backgrounds.append({**asset,'page':manifest['page'],'review_manifest_digest':digest(manifest)})
    return {'status':'DRAFT_ONLY_READY','publication_approved':False,'binding':binding,'backgrounds':backgrounds,
        'source_basis':{'reference_record_digest':digest(original),'bundle_digest':digest(bundle),
            'primary_pdf_sha256':hashlib.sha256(pdf).hexdigest(),'corrections_digest':digest(audit),
            'regions_digest':digest(regions),'furniture_review_digest':digest(furniture)},
        'scope':'source structure and frame binding; generated content still requires page review'}
