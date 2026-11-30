"""PDF conversion wrapper preserving a verified Word preview when PDF fails."""
from hashlib import sha256


class PdfConversionError(Exception):
    """Raised when PDF generation fails after a Word preview has been saved."""

    def __init__(self, reason, partial_result):
        super().__init__(reason)
        self.reason = reason
        self.partial_result = partial_result


def convert_and_check_pdf(source, docx, word_asset, content, data, compiled, store,
                          warnings, *, canonical, scoring, previews=None, session_id=None):
    """Convert DOCX to PDF and run template checks, retaining Word on PDF errors."""
    from .docx_helpers import pdf_from_docx
    from .canonical_student_word import PDF_MEDIA, read_candidate_asset
    from .layout_metrics import page_metrics
    from .template_quality import check_template_output, source_reference_pdf

    reference_mode = data['spec'].get('content_outline', {}).get('reference_content_mode', 'questions')
    if reference_mode not in {'questions', 'layout_only'}:
        raise ValueError('参考卷用途无效，不能确定分页检查依据')

    try:
        source_pdf = source_reference_pdf(source)
        if previews:
            files = {asset['media_type']: asset for asset in previews}
            pdf = read_candidate_asset(files, PDF_MEDIA, store)
        else:
            pdf = pdf_from_docx(docx, font_warnings=warnings, preserve_word_layout=canonical)

        def check(pdf_bytes):
            return check_template_output(
                source, docx, content, source_pdf, pdf_bytes,
                reference_mode=reference_mode,
                validated_word=canonical,
                scoring=scoring if canonical else None,
            )

        quality = check(pdf)
        if canonical and not previews and quality.get('missing_pdf_nodes') and not quality.get('missing_word_nodes'):
            from .pdf_text_width import without_balanced_width
            conversion_copy = without_balanced_width(docx)
            if conversion_copy:
                retry = pdf_from_docx(conversion_copy, preserve_word_layout=True)
                checked = check(retry)
                if checked['status'] == 'PASS':
                    pdf, quality = retry, checked
    except (OSError, ValueError, RuntimeError) as exc:
        reason = str(exc) or type(exc).__name__
        partial_result = {
            'compiled': compiled,
            'previews': [word_asset],
            'quality': {
                'status': 'FAIL',
                'issues': [f'Word 预览已生成，PDF 转换失败：{reason}'],
                'warnings': list(warnings),
                'word_ready': True,
                'pdf_ready': False,
            },
            'candidate_sha256': sha256(docx).hexdigest(),
            'word_ready': True,
            'pdf_ready': False,
            'pdf_error': reason,
        }
        raise PdfConversionError(reason, partial_result) from exc

    if not previews:
        directory = 'draft-layout-' + (session_id or '')
        pdf_asset = store.save(directory, 'layout-preview.pdf', pdf)
        previews = [word_asset, pdf_asset]
    quality['warnings'].extend(warnings)
    return {
        'compiled': compiled,
        'previews': previews,
        'quality': quality,
        'review_geometry': page_metrics(pdf),
        'candidate_sha256': sha256(docx).hexdigest(),
        'word_ready': True,
        'pdf_ready': True,
        'review_pdf_bytes': {'source': source_pdf, 'output': pdf},
    }
