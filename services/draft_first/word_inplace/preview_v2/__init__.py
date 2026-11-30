"""Template-preserving Word preview renderer (structure-mismatch fallback)."""
from services.draft_first.template_source_safety import normalize_source_docx
from .quality import PreviewQualityError, assert_preview
from .render import compose

RENDERER = 'word-inplace-v2.20261123.1'


def preview_inplace_word(source, content, spec, scoring=None, assets=None, store=None, *, slot_mapper=None):
    """Render the current public draft into a copy of the uploaded Word template."""
    clean = normalize_source_docx(source)
    result = compose(clean, content, spec, scoring=scoring, assets=assets, store=store, slot_mapper=slot_mapper)
    quality = assert_preview(source, result['docx'], content, spec, result['evidence'],
                             result['header_before'], result['frame_tables'],
                             result.get('writing_grid'), scoring=scoring,
                             preserved_images=result.get('preserved_images', 0))
    from ..floating_tables import aligned_floating_tables
    return {'docx': aligned_floating_tables(result['docx']), 'quality': quality, 'evidence': result['evidence']}
