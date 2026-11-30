"""Bounded teacher correction of a source-proven combined metadata heading."""
from copy import deepcopy

from services.reference_layout.native_context import native_public_context
from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_model import parts
from .native_template_workflow import compile_proposal, freeze_native, native_source


def corrected_metadata(session, bundle, source_sha256, manifest_digest):
    state = session['state']
    record, original = state.get('native_template'), state.get('structure')
    if not record or not original:
        raise ValueError('当前没有已校验的原生模板')
    frozen = freeze_native(record, original, bundle)
    if frozen['source_sha256'] != source_sha256 or frozen['manifest_digest'] != manifest_digest:
        raise ValueError('原生模板版本已变化，请刷新')
    task = state.get('task') or {}
    workflow = state.get('workflow') or {}
    if task.get('status') in {'PENDING', 'QUEUED', 'RUNNING', 'UNKNOWN', 'RECONCILING', 'CANCEL_REQUESTED'} or workflow.get('stage') in {
            'planning', 'generating', 'rendering', 'template_completion'}:
        raise ValueError('当前任务仍在执行，不能修改标题绑定')
    draft = workflow.get('draft') or {}
    expected = native_public_context(draft, {}).get('context/grade_subject_label')
    if not expected:
        raise ValueError('请先确认年级与学科')
    manifest = record['manifest']
    entries = deepcopy(manifest['entries'])
    if any('context/grade_subject_label' in entry.get('selectors', []) for entry in entries):
        raise ValueError('合并标题已绑定')
    _, paragraphs = source_tree(native_source(bundle, normalization=record.get('source_normalization')))
    from services.reference_layout.native_selectors import flatten_selectors
    candidates, before_questions = [], True
    by_id = {entry['paragraph_id']: entry for entry in entries}
    for pid in paragraphs:
        entry = by_id.get(pid)
        if not entry:
            continue
        selectors = entry.get('selectors', [])
        if any(not value.startswith('context/') for value in flatten_selectors(selectors)):
            before_questions = False
        if not before_questions or entry['action'] != 'replace' or selectors != [None] or entry.get('images'):
            continue
        groups = parts(paragraphs[entry['paragraph_id']])
        if len(groups) == 1 and ''.join(node.text or '' for node in groups[0]) == expected:
            candidates.append(entry)
    if len(candidates) != 1:
        raise ValueError('无法唯一证明原卷合并标题与已确认年级学科一致')
    entry = candidates[0]
    field = 'native_binding_proposal.bindings.' + entry['paragraph_id']
    notes = original.get('unresolved', [])
    if sum(note.get('field') == field for note in notes) != 1:
        raise ValueError('没有唯一对应的标题待核对记录')
    entry['selectors'] = ['context/grade_subject_label']
    for item in entries:
        item.pop('node_hash', None)
    structure = deepcopy(original)
    structure['version'] += 1
    structure['unresolved'] = [note for note in notes if note.get('field') != field]
    proposal = {'schema_version': 1, 'source_sha256': source_sha256,
        'student_section_id': manifest.get('student_section_id'),
        'asset_semantics': deepcopy(record.get('asset_semantics', {})), 'bindings': entries}
    native = compile_proposal(bundle, structure, proposal, normalization=record.get('source_normalization'))
    from .structure_repair_shape import validate_shape_closure
    validate_shape_closure(native)
    return structure, native


def bind_metadata(session_id, version, source_sha256, manifest_digest, repository=None, document_repository=None):
    from .repository import WorkbenchRepository, WorkbenchConflict
    from services.template_documents.repository import TemplateDocumentRepository
    repo = repository or WorkbenchRepository()
    session = repo.get(session_id)
    if not session or session['version'] != version:
        raise WorkbenchConflict('会话版本已变化，请刷新')
    template_id = session['state']['structure']['template_id']
    bundle = (document_repository or TemplateDocumentRepository()).get_source_bundle(template_id) or {}
    structure, native = corrected_metadata(session, bundle, source_sha256, manifest_digest)
    if not repo.save_structure(session_id, version, structure, [], native_template=native):
        raise WorkbenchConflict('会话不存在，未保存')
