"""Small physical files and pure extraction doubles for upload purpose isolation."""
import hashlib
from io import BytesIO
from docx import Document
from PIL import Image
from services.workbench.upload_source_purposes import validate_purposed_files, bind_source_purposes, purpose_digest
from services.workbench.file_reference_admission import prepare_upload_references


def files():
    picture = BytesIO(); Image.new('RGB', (8, 8), 'white').save(picture, format='PNG')
    doc = Document(); doc.add_paragraph('辅助范围'); word = BytesIO(); doc.save(word)
    return [('范围.png', picture.getvalue()), ('参考卷.pdf', b'%PDF-1.4\nsynthetic'), ('补充.docx', word.getvalue())]


def snapshot_case(items=None, indexes=None):
    items = items or files()[:2]
    prepared, indexes = validate_purposed_files(items, [1] if indexes is None else indexes)
    refs = [{'asset_id': f'a{i}', 'filename': item['filename'], 'media_type': item['media_type'],
             'sha256': hashlib.sha256(item['bytes']).hexdigest(), 'storage_key': f'key{i}', 'role': 'original'}
            for i, item in enumerate(prepared)]
    refs = bind_source_purposes(refs, indexes, 'revision')
    digest = purpose_digest(refs, 'revision')
    snapshot = {'template_id': 'template', 'source_revision': 'revision', 'file_refs': refs,
                'structure_upload_indexes': indexes, 'source_purpose_digest': digest}
    job = {'job_id': 'job', 'template_id': 'template', 'source_revision': 'revision',
           'workbench_session_id': 'session', 'workbench_target_version': 4,
           'deadline_utc': '2099-01-01T00:00:00+00:00', 'structure_upload_indexes': indexes,
           'source_purpose_digest': digest, 'automatic_supplementary_indexes': [i for i in range(len(items)) if i not in indexes]}
    selected = job['automatic_supplementary_indexes']
    job['file_references'] = prepare_upload_references(job, snapshot, selected, [name for name, _ in items])
    return items, snapshot, job


class Store:
    def __init__(self, items): self.data = {f'key{i}': data for i, (_, data) in enumerate(items)}; self.reads = []
    def read(self, key): self.reads.append(key); return self.data[key]


def extracted(prepared, *_, **options):
    originals = [item['original_ref'] for item in prepared]
    text = 'MAIN_2_QUESTIONS_SCORE_10' if originals[0]['source_purpose'] == 'template' else 'AUX_CHAPTER_RANGE_ONLY'
    return {'complete': True, 'errors': [], 'assets': originals,
            'pages': [{'asset_id': original['asset_id'], 'page': i+1} for i, original in enumerate(originals)],
            'segments': [{'asset_id': original['asset_id'], 'source_id': f'f{i}-source', 'kind': 'text', 'text': text}
                         for i, original in enumerate(originals)],
            'reference_layout': {'source_sha256': 'primary-layout', 'pages': ['layout-page']}}
