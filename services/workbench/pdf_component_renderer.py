"""Render editable fixed PDF-origin frames, then verify actual page glyphs."""
from io import BytesIO
import hashlib
from docx import Document
from docx.enum.section import WD_SECTION
from docx.shared import Twips,Pt
from .plan_resume_guard import digest
from .pdf_component_content import component_values,furniture_text
from .reference_layout_docx import paragraph
from .reference_layout_errors import LayoutRenderError
from services.template_documents.source_conversion import docx_to_pdf


def render_pdf_components(binding,questions,spec,structure,*,converter=docx_to_pdf,reviewed_backgrounds=None):
    if (binding.get('digest')!=digest({k:v for k,v in binding.items() if k!='digest'})
            or binding.get('structure_digest')!=digest(structure) or binding.get('publication_approved') is not False):
        raise ValueError('PDF_COMPONENT_FROZEN_BINDING_CHANGED')
    values=component_values(binding,questions,structure);document=Document();expected=[];assets=[]
    adjustments=[]
    for i,page in enumerate(binding['pages']):
        section=document.sections[0] if i==0 else document.add_section(WD_SECTION.NEW_PAGE)
        size=page['page_size_pt'];section.page_width=Twips(round(size['width']*20));section.page_height=Twips(round(size['height']*20))
        section.top_margin=section.bottom_margin=section.left_margin=section.right_margin=Twips(0)
        section.header_distance=section.footer_distance=Twips(0)
        if reviewed_backgrounds is not None:
            background=reviewed_backgrounds.get(page['page'])
            if not background or hashlib.sha256(background['png']).hexdigest()!=background['sha256']:
                raise ValueError('PDF_REVIEWED_FURNITURE_CHANGED')
            from .pdf_component_image import anchored_image
            box={'x':0,'y':0,'width':size['width'],'height':size['height']}
            anchored_image(document,box,background['png'],len(assets),behind_text=True)
            assets.append({'id':'furniture-page-'+str(page['page']),'page':page['page'],'bbox':box,'sha256':background['sha256']})
        for row in [r for r in binding['furniture']+binding['components'] if r['page']==page['page']]:
            value=furniture_text(row,spec,structure) if 'field' in row else values[row['id']]
            if isinstance(value,str):
                # Generated text replaces the source run; if it does not fit the
                # frozen ink box, shrink only this run rather than fail the paper.
                from .pdf_component_fit import fit_style, scaled_style
                fragments=row.get('public_source_fragments') or []
                unchanged=bool(fragments) and ''.join(value.split())==''.join(
                    ''.join(fragment['text'].split()) for fragment in fragments)
                scale=None if unchanged else fit_style(value,row)
                if scale:
                    row=scaled_style(row,scale)
                    adjustments.append({'id':row['id'],'page':page['page'],'scale':scale})
                # OCR measures ink, while Word wraps at typographic advance.
                # Allow a trailing side-bearing in the container, never in the
                # accepted ink region. The unchanged glyph gate below rejects
                # every actual character that exceeds the source-bound bbox.
                from .pdf_component_font_metrics import advance_frame,text_rows
                for fragment in text_rows(row,value):
                    paragraph(document,advance_frame(fragment),fragment['text'],fragment['style'])
                    expected.append(fragment)
            else:
                from services.diagram_assets import load_native_diagram_png
                from .native_figure_layout import native_scientific_png
                from services import diagram_assets
                import json
                raw=load_native_diagram_png(value['asset_id'],value['alt'])
                metadata=json.loads((diagram_assets.ASSET_DIR/(value['asset_id']+'.json')).read_text())
                if row.get('source_graphic_geometry'):
                    from services.reference_layout.pdf_flowchart_render import render_source_flowchart
                    raw,_=render_source_flowchart(metadata['spec'],row['source_graphic_geometry'],(row['bbox']['width'],row['bbox']['height']))
                elif metadata['spec'].get('kind')=='scientific':raw,_=native_scientific_png(raw,metadata['spec'],(row['bbox']['width'],row['bbox']['height']))
                from .pdf_component_image import anchored_image
                anchored_image(document,row['bbox'],raw,len(assets))
                assets.append({'id':row['id'],'page':page['page'],'bbox':row['bbox'],'sha256':hashlib.sha256(raw).hexdigest()})
    stream=BytesIO();document.save(stream);docx=stream.getvalue();pdf=converter(docx)
    from .pdf_component_pdf_check import verify_component_pdf
    failures,details=verify_component_pdf(pdf,binding['pages'],expected)
    from .pdf_component_image import verify_image_positions
    image_failures,image_positions=verify_image_positions(pdf,assets,binding['pages']);failures.extend(image_failures)
    report={'backend':'pdf_components_v1','status':'REVIEW','accepted':False,'source_sha256':binding['source_sha256'],
        'component_digest':binding['digest'],'structure_digest':binding['structure_digest'],'page_count':len(binding['pages']),
        'student_docx_sha256':hashlib.sha256(docx).hexdigest(),'student_pdf_sha256':hashlib.sha256(pdf).hexdigest(),
        'glyph_checks':details,'assets':assets,'image_positions':image_positions,'issues':failures,
        'fit_adjustments':adjustments,'answer_validation':'NOT_RUN','blind_solve':'NOT_RUN'}
    if failures:
        report['status']='OVERFLOW';error=LayoutRenderError(report)
        error.candidate_docx=docx;error.candidate_pdf=pdf;raise error
    report['mechanical_pdf_validation']={'status':'PASS'}
    return docx,pdf,report
