"""Fail-closed mechanical-equivalence admission for an independent Word variant."""
import hashlib
import time

from services.template_documents.source_conversion import docx_to_pdf
from .native_source_normalization import normalize_native_source
from .native_source_normalization_measure import layout_engine_frames
from .native_source_normalization_previews import original_equation_previews
from .native_source_normalization_raster import exact_vector_png
from .native_source_normalization_pdf import compare_normalization_pdfs

FO = 'urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0'


class NativeNormalizationError(ValueError):
    def __init__(self, report):
        super().__init__('NATIVE_NORMALIZATION_EQUIVALENCE_FAILED')
        self.report = report


def _remaining(deadline):
    value = deadline - time.monotonic()
    if value <= 0: raise TimeoutError('NATIVE_NORMALIZATION_DEADLINE_EXPIRED')
    return min(90, value)


def _logical_frames(original, normalized, manifest):
    results=[]
    for item in manifest['objects']:
        before=[f for f in original['frames'] if f['kind']=='image' and f['payload_sha256']==item['original_media_sha256']]
        after=[f for f in normalized['frames'] if f['kind']=='image' and f['payload_sha256']==item['normalized_media_sha256']]
        if len(before)!=1 or len(after)!=1:raise ValueError('NORMALIZATION_LOGICAL_FRAME_NOT_UNIQUE')
        a,b=before[0],after[0]
        margins=['{%s}margin-%s'%(FO,side) for side in ('left','right','top','bottom')]
        if any(a[k]!=b[k] for k in ('width','height')):
            raise ValueError('NORMALIZATION_LOGICAL_FRAME_SIZE_CHANGED')
        if any(a['graphic_properties'].get(key)!='0cm' or b['graphic_properties'].get(key)!='0cm' for key in margins):
            raise ValueError('NORMALIZATION_LOGICAL_FRAME_MARGIN_CHANGED')
        results.append({'relationship_id':item['relationship_id'],'original_media_sha256':item['original_media_sha256'],
            'normalized_media_sha256':item['normalized_media_sha256'],'width':a['width'],'height':a['height'],
            'margins':'ZERO_EXACT','binding':'EXACT_PAYLOAD_SHA_UNIQUE_FODT_FRAME'})
    return results


def _require_equivalent(report):
    pages=report['pages']
    valid=report['all_registered_images_located'] and report['registered_frame_count_matches']
    valid &= all(page['source_chars']==page['normalized_chars'] and page['outside_changed_pixels']==0 for page in pages)
    valid &= all(frame['missing_ink_beyond_one_pixel']==0 and frame['extra_ink_beyond_one_pixel']==0
        for page in pages for frame in page['normalized_frames'])
    report.update(status='PASS' if valid else 'FAIL',accepted=bool(valid))
    if not valid:raise NativeNormalizationError(report)


def prepare_equivalent_native_source(original: bytes, deadline_monotonic):
    """Return variant+manifest only after strict deterministic mechanical checks."""
    source_pdf=docx_to_pdf(original,timeout_seconds=_remaining(deadline_monotonic))
    source_frames=layout_engine_frames(original,timeout_seconds=_remaining(deadline_monotonic))
    pixels,provenance=original_equation_previews(original,source_pdf,source_frames)
    def raster(data,deadline):
        _remaining(deadline)
        key=hashlib.sha256(data).hexdigest()
        return pixels[key] if key in pixels else exact_vector_png(data,deadline)
    normalized,manifest=normalize_native_source(original,rasterize=raster,deadline=deadline_monotonic)
    actual_pdf=docx_to_pdf(normalized,timeout_seconds=_remaining(deadline_monotonic))
    actual_frames=layout_engine_frames(normalized,timeout_seconds=_remaining(deadline_monotonic))
    logical=_logical_frames(source_frames,actual_frames,manifest)
    _remaining(deadline_monotonic)
    report=compare_normalization_pdfs(source_pdf,actual_pdf,normalized,manifest)
    source_rects={row['relationship_id']:row for row in provenance}
    for page in report['pages']:
        for frame in page['normalized_frames']:
            before=source_rects.get(frame['relationship_id'])
            if before is None:continue  # The original DrawingML vector uses the exact logical-frame proof.
            delta=[b-a for a,b in zip(before['source_pdf_rect_pt'],frame['rect_pt'])]
            frame.update(original_pdf_rect_pt=before['source_pdf_rect_pt'],pdf_matrix_delta_pt=delta)
            if before['source_pdf_page']!=page['page'] or max(map(abs,delta))>1/20+1e-8:
                raise ValueError('NORMALIZATION_PDF_FRAME_CHANGED_BEYOND_WORD_TWIP')
    report['logical_geometry']='EXACT_FODT_FRAME_AND_ZERO_MARGINS'
    report['pdf_image_matrix_quantization_pt']=1/20
    report['logical_frames']=logical
    _require_equivalent(report)
    _remaining(deadline_monotonic)
    manifest.update(equivalence=report,source_pdf_preview_provenance=provenance,
        validator='native-source-normalization.v1',visual_status='MECHANICAL_EQUIVALENCE_PASS',
        accepted=True,semantic_review='REVIEW',publication_approved=False)
    return normalized,manifest
