"""Native student draft artifacts under an independently validated system manifest."""
import hashlib
from io import BytesIO

from pypdf import PdfReader

from services.diagram_assets import load_native_diagram_png
from services.reference_layout.native_context import native_public_context
from services.reference_layout.native_render import render_native_public
from services.template_documents.source_conversion import docx_to_pdf


def _document_text(docx):
    from zipfile import BadZipFile, ZipFile
    from lxml import etree as ET
    try:
        with ZipFile(BytesIO(docx)) as archive:
            root = ET.fromstring(archive.read('word/document.xml'))
    except (BadZipFile, KeyError, OSError, ValueError):
        return None
    return ''.join(node.text or '' for node in root.iter() if node.tag.endswith('}t'))


def render_native_generated(job, rows, record, structure, source_docx):
    from services.reference_layout.fidelity_policy import resolve, MAJOR, description
    fidelity = resolve((job.get('reference_layout_snapshot') or {}).get('fidelity_policy'))
    native = record.get('native_template') or {}
    validation = native.get('system_validation') or {}
    manifest = native.get('manifest') or {}
    from .structure_evidence import native_report_binding
    binding = native_report_binding(structure, native)
    if validation.get('status') != 'DRAFT_ONLY_READY':
        raise ValueError('NATIVE_SYSTEM_VALIDATION_REQUIRED')
    if validation.get('manifest_digest') != manifest.get('manifest_digest'):
        raise ValueError('NATIVE_SYSTEM_VALIDATION_STALE')
    from services.reference_layout.native_manifest import digest
    capability = manifest.get('source_validation') or {}
    if (validation.get('source_validation_digest') != digest(capability)
            or validation.get('renderer_version') != capability.get('renderer_version')
            or validation.get('publication_approved') is not False):
        raise ValueError('NATIVE_SYSTEM_CAPABILITY_STALE')
    if not source_docx:
        raise ValueError('NATIVE_TRUSTED_SOURCE_REQUIRED')
    questions = [row['candidate']['public'] for row in rows]
    from .native_shared_choices import shared_choice_banks
    banks = shared_choice_banks(native,source_docx,structure)
    shared = {q['local_id']:{k:banks[q['material_group_id']][k] for k in ('component_paths','option_ids','source_labels')}
        for q in questions if q.get('material_group_id') in banks and q.get('kind')=='material_group'}
    presentation, table_layout, figures = {}, {}, {}
    from .native_figure_layout import figure_transform
    from .native_blank_grid_requirements import blank_grid_map
    from services.reference_layout.native_public import public_atoms
    grids=blank_grid_map(native,source_docx) if job['spec_snapshot'].get('subject_label')=='语文' else {}
    transform = figure_transform(figures,grids,public_atoms(questions),record.get('selector_aliases'))
    semantic = native.get('semantic_profile') or {}
    from .native_system_assets import public_system_assets
    system_assets, asset_resolver = public_system_assets(native)
    from .native_prelude_public import public_prelude_context
    fresh_context = public_prelude_context(native, job['spec_snapshot'], structure)
    docx = render_native_public(source_docx, structure, manifest, questions,
        public_context={**native_public_context(job['spec_snapshot'], structure), **fresh_context}, public_assets=system_assets,
        numbering_roles=semantic.get('numbering_roles'), semantic_components=semantic.get('components'), shared_choice_bindings=shared,
        question_aliases=record.get('question_aliases'), selector_aliases=record.get('selector_aliases'), presentation_report=presentation, table_layout_report=table_layout, asset_resolver=asset_resolver, asset_transform=transform)
    from services.reference_layout.native_question_coverage import missing_questions
    document_text = _document_text(docx)
    dropped = missing_questions(questions, document_text) if document_text is not None else []
    metadata_only = (presentation.get('student_envelope') or {}).get('metadata_only_public_owners', [])
    dropped = [owner for owner in dropped if not any(q['local_id'] == owner and q.get('children')
        and owner in metadata_only for q in questions)]
    if dropped:
        from .reference_layout_errors import LayoutRenderError
        raise LayoutRenderError({**binding, 'status': 'FAIL', 'accepted': False, 'page_count': 0,
            'overflow': [], 'issues': [{'code': 'QUESTION_RENDER_INCOMPLETE',
                'message': '原生排版未放入以下题目：' + '、'.join(dropped[:8])}]})
    from services.reference_layout.native_baseline import student_source_package
    from services.reference_layout.native_pdf_gate import validate_native_pdf
    lineboxes = None;fallback = None
    if fidelity == MAJOR:
        fallback = {'pagination_matches_source': False, 'policy': fidelity, 'failures': []}
    if semantic.get('version') in {2,3} and fidelity != MAJOR:
        from services.reference_layout.native_lineboxes import preserve_source_lineboxes
        from services.reference_layout.native_source_flow import SourceFlowError
        try:
            docx, lineboxes = preserve_source_lineboxes(source_docx, docx, manifest,
                structure_version=structure['version'], profile_digest=binding['semantic_profile_digest'])
        except SourceFlowError as exc:
            from .layout_fallback import authorized
            if not authorized(job.get('workbench_session_id')): raise
            # 经教师显式授权的兜底：沿用原模板与字体，但允许重新分页；文件必须标注待复核。
            fallback = {'pagination_matches_source': False,
                'failures': (exc.report or {}).get('failures') or []}
            lineboxes = exc.report or {}
    from services.reference_layout.native_collision_avoidance import apply_authorized_avoidance, verify_authorized_avoidance_pdf
    docx, collision_report = apply_authorized_avoidance(source_docx, docx, manifest, lineboxes or {})
    from services.reference_layout.native_public_footer import restore_public_footer_frames, verify_public_footer_pdf
    footer_report = {'status': 'NOT_APPLIED_PUBLIC_TITLE_UNAVAILABLE'}
    if job['spec_snapshot'].get('title'):
        docx, footer_report = restore_public_footer_frames(source_docx, docx,
            job['spec_snapshot']['title'], converter=docx_to_pdf)
    from services.reference_layout.native_plain_footer import restore_plain_public_footers,verify_plain_footer_pdf
    plain_footer={'status':'NOT_APPLIED_PUBLIC_TITLE_UNAVAILABLE','items':[]}
    if job['spec_snapshot'].get('title'):
        docx,plain_footer=restore_plain_public_footers(source_docx,docx,job['spec_snapshot']['title'],
            job['spec_snapshot'].get('subject_label',''))
    baseline_docx = student_source_package(source_docx, manifest, structure)
    if fidelity == MAJOR:
        from services.reference_layout.native_visible_anchors import repair_off_page_pictures
        docx, presentation['off_page_picture_repairs'] = repair_off_page_pictures(docx)
        from services.reference_layout.fidelity_policy import section_geometry
        if section_geometry(baseline_docx) != section_geometry(docx):
            raise ValueError('NATIVE_MAJOR_PAPER_OR_COLUMNS_CHANGED')
    baseline_pdf = docx_to_pdf(baseline_docx)
    pdf = docx_to_pdf(docx)
    verify_public_footer_pdf(pdf, footer_report, job['spec_snapshot'].get('title'))
    verify_plain_footer_pdf(pdf,plain_footer)
    verify_authorized_avoidance_pdf(pdf, collision_report)
    mechanical = validate_native_pdf(docx, pdf, baseline_pdf, fidelity_policy=fidelity)
    if mechanical['status'] != 'PASS':
        from .reference_layout_errors import LayoutRenderError
        raise LayoutRenderError({**binding, 'status': 'OVERFLOW', 'accepted': False,
            'page_count': len(mechanical['actual']), 'overflow': [],
            'issues': [{'code': code, 'message': code} for code in mechanical['errors']],
            'mechanical_pdf_validation': mechanical, 'native_boolean_presentation': presentation,
            'native_table_layout': table_layout, 'native_source_lineboxes': lineboxes, 'native_figure_layout': figures, 'native_public_footer': footer_report, 'native_collision_avoidance': collision_report})
    pages = PdfReader(BytesIO(pdf), strict=True).pages
    if not pages:
        raise ValueError('NATIVE_EMPTY_PDF')
    # This is a printable draft, not a visual/teaching acceptance certificate.
    owners = list(dict.fromkeys(str(item.get('owner')) for item in (fallback or {}).get('failures') or []
                                if isinstance(item, dict) and item.get('owner')))[:6]
    issues = [{'code': 'NATIVE_VISUAL_REVIEW_REQUIRED',
        'message': '原生学生草稿已生成，逐页版式与教学审核仍须复核；答案和盲解未执行'}]
    if fallback:
        issues.insert(0, {'code': 'LAYOUT_FALLBACK_REFLOWED',
            'message': '沿用原模板的主要版式，允许有限排版调整；逐页复核后才可使用',
            **({'owners': owners} if owners else {})})
    report = {**binding, 'status': 'REVIEW', 'accepted': False, 'page_count': len(pages),
        'fidelity': description(fidelity),
        'source_sha256': manifest['source_sha256'], 'manifest_digest': manifest['manifest_digest'],
        'layout_hash': None, 'locked_version': None, 'overflow': [],
        'pagination_matches_source': fallback is None, 'layout_fallback': fallback,
        'issues': issues,
        'student_docx_sha256': hashlib.sha256(docx).hexdigest(),
        'student_pdf_sha256': hashlib.sha256(pdf).hexdigest(),
        'answer_validation': 'NOT_RUN', 'blind_solve': 'NOT_RUN',
        'mechanical_pdf_validation': mechanical, 'native_boolean_presentation': presentation,
        'native_table_layout': table_layout, 'native_source_lineboxes': lineboxes, 'native_figure_layout': figures, 'native_public_footer': footer_report, 'native_plain_footer': plain_footer, 'native_collision_avoidance': collision_report}
    return docx, pdf, report
