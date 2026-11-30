"""Resolve the reference chosen for this draft across question and outline modes."""
from copy import deepcopy
from services.workbench.repository import WorkbenchConflict


def layout_structure(state, spec):
    outline = spec.get('content_outline') or {}
    expected = outline.get('reference_template_id')
    if outline.get('reference_structure_deferred') is True:
        frozen = ((spec.get('layout_preferences') or {}).get('layout_profile') or {}).get('source') or {}
        if not expected or state.get('material_reference_id') != expected:
            raise WorkbenchConflict('参考卷已改变，请重新确认初稿所用模板')
        if (frozen.get('template_id') != expected or not frozen.get('source_revision')
                or not frozen.get('converted_sha256')):
            raise ValueError('原Word来源记录不完整，请重新确认参考卷')
        # Direct-material preparation deliberately omits parsed question structure.
        # Admission still checks the current source revision and bytes against frozen refs.
        return {'template_id': expected, 'source_revision': frozen['source_revision'],
                'header': {}, 'layout': {}, 'sections': [], 'unresolved': [],
                'structure_deferred': True}
    structure = state.get('structure')
    if structure:
        if expected and structure.get('template_id') != expected:
            raise WorkbenchConflict('参考卷已改变，请重新确认初稿所用模板')
        return deepcopy(structure)
    source = state.get('mineru_outline') or {}
    if (not expected or source.get('template_id') != expected
            or outline.get('reference_content_mode') != 'layout_only'
            or not source.get('source_revision')):
        raise ValueError('尚未找到与当前初稿一致的参考模板，请重新读取工作台状态')
    return {'template_id': expected, 'source_revision': source['source_revision'],
            'header': {}, 'layout': {},
            'sections': [{'title': title, 'questions': []} for title in source.get('headings', [])],
            'unresolved': []}


def validate_layout_source(structure, spec, refs):
    if structure.get('source_revision') and structure['source_revision'] != refs.get('source_revision'):
        raise WorkbenchConflict('参考模板版本已改变，请重新确认初稿所用模板')
    frozen = ((spec.get('layout_preferences') or {}).get('layout_profile') or {}).get('source') or {}
    for key in ('template_id', 'source_revision', 'original_sha256', 'converted_sha256'):
        if frozen.get(key) is not None and frozen[key] != refs.get(key):
            raise WorkbenchConflict('参考模板内容已改变，不能使用旧初稿的版式来源')
