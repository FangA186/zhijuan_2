"""Freeze only current-session sources and the teacher-selected textbook."""
from .catalogue import catalogue, digest
from .sources import collect_sources


def session_epoch(session):
    state = session['state']
    return digest({**({'curriculum_selection_hash': state['curriculum_selection']['selection_hash']} if state.get('curriculum_selection') else {}), 'structure': state.get('structure'), 'material_text_overrides': state.get('material_text_overrides'),
                   'message_text_revisions': state.get('message_text_revisions'),
                   'files': [{k: row.get(k) for k in ('id', 'template_id', 'source_purpose', 'status')} for row in session.get('files', [])],
                   'messages': [{'id': row['id'], 'text': row.get('text')} for row in session.get('messages', [])
                                if row.get('role') == 'user' and not row['id'].startswith(('requirements:', 'guidance:'))]})


def confirmed_epoch(session, confirmation):
    """Later server-generated binding receipts do not change teacher requirements."""
    ids = [row['id'] for row in confirmation.get('sources', [])]
    def keep(message):
        mid = message.get('id', '')
        if not mid.startswith('native-binding:'): return True
        return any(source.startswith('message:' + mid + ':') for source in ids)
    return session_epoch({**session, 'messages':[m for m in session.get('messages',[]) if keep(m)]})


def prepare_input(session, values, *, curriculum=None, source_loader=None):
    if curriculum is None:
        from services.curriculum import curriculum_service
        curriculum = curriculum_service
    allowed = {'curriculum_selection_hash', 'title', 'subject_label', 'grade_label', 'textbook', 'module', 'region', 'purpose', 'material_id', 'duration_minutes', 'total_score_x100', 'taught_scope'}
    if set(values) - allowed: raise ValueError('要求表单含不支持的字段')
    if values.get('purpose') not in {'diagnosis', 'formal', 'practice', 'review'}: raise ValueError('请选择考试用途')
    if type(values.get('duration_minutes')) is not int or values['duration_minutes'] <= 0: raise ValueError('请填写有效考试时长')
    from services.workbench.guidance_submission import _resolve_region
    _resolve_region(values.get('region'))
    material = curriculum.repo.get_material_by_id(values.get('material_id'))
    if not material or not material.is_visible: raise ValueError('请选择当前可用教材')
    if (values.get('subject_label'), values.get('grade_label'), values.get('module')) != (material.subject_name, material.grade_name, material.term_name):
        raise ValueError('所选教材与学科、年级或册次不一致')
    raw = values.get('taught_scope') or {}
    if not isinstance(raw.get('topics'), list) or not raw['topics']: raise ValueError('请填写范围原文')
    if type(values.get('total_score_x100')) is not int or values['total_score_x100'] <= 0:
        raise ValueError('请填写有效总分')
    tree = curriculum.repo.get_chapter_tree(material.id)
    nodes = catalogue(tree or [])
    from .selected_curriculum import selected_context, selected_sources
    selection = selected_context(session, values, curriculum)
    if selection: nodes = selection['catalogue']
    from .source_state import source_state
    source_manifest = source_state(session) if source_loader is None else {}
    sources = (source_loader or collect_sources)(session, values)
    if selection: sources += selected_sources(selection)
    if source_loader is None and source_state(session) != source_manifest:
        raise ValueError('补充材料读取期间发生变化，请重新理解')
    structure = session['state'].get('structure')
    if not structure: raise ValueError('参考卷结构尚未就绪')
    from .vision import manifest as vision_manifest
    vision = vision_manifest(session)
    frozen = {'values': values, 'sources': sources, 'source_state': source_manifest, 'catalogue': nodes, 'catalogue_hash': digest(nodes),
              'structure': structure, 'epoch': session_epoch(session), 'vision': vision,
              # Canonical subset: to_dict() embeds raw_data, which differs between the
              # catalogue-loaded and vocab-fallback paths and would break input_hash stability.
              'material': {'id': material.id, 'title': material.title, 'dims': material.dims}}
    if selection: frozen['curriculum_selection'] = selection
    frozen['input_hash'] = digest(frozen)
    return frozen
