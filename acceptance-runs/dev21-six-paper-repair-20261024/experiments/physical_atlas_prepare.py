"""Admit lossless option tiling only after full-page mechanical equivalence."""
import hashlib
import time
from copy import deepcopy
from services.reference_layout.native_option_atlas import split_option_atlases
from services.reference_layout.native_source_normalization_pdf import compare_normalization_pdfs
from services.reference_layout.native_source_normalization_prepare import _require_equivalent
from services.reference_layout.image_vision import _run
from services.template_documents.source_conversion import docx_to_pdf
from services.template_search.storage import TemplateFileStore
from .native_template_workflow import native_source


def prepare_atlas_variant(bundle, normalization, template_id, *, timeout=180, selected_rids=None):
    source=native_source(bundle,normalization=normalization);deadline=time.monotonic()+timeout
    def remaining():
        value=deadline-time.monotonic()
        if value<=0:raise TimeoutError('NATIVE_OPTION_ATLAS_DEADLINE')
        return value
    split,proof=split_option_atlases(source,selected_rids=selected_rids,
        recognize=lambda raw:_run(raw,remaining(),True,choice_labels=True))
    if not proof['option_atlases']:return normalization,proof
    before=docx_to_pdf(source,timeout_seconds=min(90,remaining()))
    after=docx_to_pdf(split,timeout_seconds=min(90,remaining()))
    report=compare_normalization_pdfs(before,after,split,proof)
    _require_equivalent(report)
    remaining()
    artifact=TemplateFileStore().save(template_id,'native-option-atlases.docx',split)
    manifest={**proof,'schema_version':1,'validator':'native-source-option-atlas.v1',
        'original_sha256':normalization['manifest']['original_sha256'],
        'parent_normalized_sha256':hashlib.sha256(source).hexdigest(),
        'parent_normalization':deepcopy(normalization),'normalized_sha256':hashlib.sha256(split).hexdigest(),
        'equivalence':report,'accepted':True,'visual_status':'MECHANICAL_EQUIVALENCE_PASS',
        'semantic_review':'REVIEW','publication_approved':False}
    return {'artifact':artifact,'manifest':manifest},proof
