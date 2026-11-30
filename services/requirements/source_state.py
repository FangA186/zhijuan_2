"""Bind supplementary extraction to the exact persisted source revision."""
from .catalogue import digest


def source_ids(session):
    return sorted({f['template_id'] for f in session.get('files', [])
                   if f.get('kind') == 'original' and f.get('source_purpose') == 'supplementary'
                   and f.get('template_id')})


def source_state(session):
    identities = source_ids(session)
    if not identities: return {}
    from services.template_documents.repository import TemplateDocumentRepository
    repo = TemplateDocumentRepository()
    result = {}
    for identity in identities:
        revision = repo.get_source_revision(identity)
        bundle = repo.get_source_bundle(identity)
        if not revision or bundle is None: raise ValueError('补充材料来源尚未就绪')
        result[identity] = {'revision': revision, 'bundle_hash': digest(bundle)}
    return result


def assert_source_state(conn, frozen):
    from services.workbench.repository import WorkbenchConflict
    for identity, expected in frozen.get('source_state', {}).items():
        row = conn.execute('SELECT source_revision,source_bundle FROM exam_template_document_sources WHERE template_id=%s FOR SHARE', (identity,)).fetchone()
        if not row or row[0] != expected['revision'] or digest(row[1]) != expected['bundle_hash']:
            raise WorkbenchConflict('补充材料来源已变化，请重新理解')
