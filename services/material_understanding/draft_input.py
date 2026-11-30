"""Freeze confirmed form fields while retaining readable original materials."""
from datetime import datetime, timezone
import json

from services.requirements.catalogue import catalogue, digest
from services.requirements.input import session_epoch
from services.requirements.selected_curriculum import selected_context
from services.requirements.source_state import source_state
from services.draft_first.input import _values, _reference_docx
from services.draft_first.layout_profile import build_layout_preferences
from services.draft_first.paper_delivery import freeze_delivery
from .sources import collect, matches_epoch


def prepare(session, values, curriculum):
    result = session['state'].get('material_understanding') or {}
    if (result.get('status') not in {'COMPLETED', 'PARTIAL', 'MANUAL_OVERRIDE'}
            or not matches_epoch(session, result.get('input_epoch'))):
        raise ValueError('请先完成当前材料的AI理解')
    mode_map = {'COMPLETED': 'completed', 'PARTIAL': 'partial', 'MANUAL_OVERRIDE': 'manual_override'}
    understanding_mode = mode_map[result['status']]
    ignored_file_ids = list(result.get('ignored_file_ids') or [])
    values, material, selection = _values(session, values, curriculum)
    policy = values.get('reference_question_policy', 'strict')
    if policy not in ('strict', 'layout_only', 'declared_slots', 'known_only'):
        raise ValueError('参考卷用途无效')
    values['reference_question_policy'] = policy
    selected = selected_context(session, values, curriculum) if selection else None
    nodes = selected['catalogue'] if selected else catalogue(curriculum.repo.get_chapter_tree(material.id) or [])
    if selection:
        values['curriculum_selection_hash'] = selection['selection_hash']
        values['taught_scope'] = {'topics': list(selection['allowed_leaf_ids'])}
    elif not (values.get('taught_scope') or {}).get('topics'):
        raise ValueError('请填写考试范围')
    context, paths, source_epoch = collect(session)
    sources = [{'id': s['source_id'], 'text': json.dumps(s, ensure_ascii=False)} for s in context['sources']]
    tid = session['state'].get('material_reference_id') or (session['state'].get('structure') or {}).get('template_id')
    # Empty sections explicitly mean deferred structure, never an invented parsed paper.
    structure = {'template_id': tid, 'header': {}, 'layout': {}, 'sections': [],
                 'unresolved': [], 'structure_deferred': True}
    from zipfile import BadZipFile
    import xml.etree.ElementTree as ET
    from lxml.etree import XMLSyntaxError
    from services.draft_first.reading_volume import reference_reading_volumes
    docx, refs = _reference_docx(structure) if tid else (None, None)
    try:
        reading_volumes = reference_reading_volumes(docx)
        layout_preferences = build_layout_preferences(structure, docx_bytes=docx, source_refs=refs)
    except (BadZipFile, XMLSyntaxError, ET.ParseError, KeyError, ValueError):
        if docx is None:
            raise
        docx = None
        refs = {'read_status': 'UNSUPPORTED'}
        reading_volumes = []
        layout_preferences = build_layout_preferences(structure, docx_bytes=None, source_refs=refs)
    delivery = freeze_delivery(session, values, structure)
    target = values.get('target_total_score_x100')
    if target is not None and (type(target) is not int or target <= 0):
        raise ValueError('目标总分须为正整数或未定')
    snapshot = source_state(session)
    spec = {'schema_version': 1, 'exam_id': session['exam_id'], 'mode': 'draft_first_v1',
            'revision': session['version'], 'title': values['title'], 'region': values['region'],
            'duration_minutes': values['duration_minutes'], 'purpose': values['purpose'],
            'difficulty_level': values['difficulty_level'],
            'difficulty_distribution': values['difficulty_distribution'], 'question_styles': values['question_styles'],
            **({'style_preference': values['style_preference']} if values.get('style_preference') else {}),
            'paper_delivery': delivery, 'curriculum_selection': selected or {},
            **({'listening_config': values['listening_config']} if values.get('listening_config') else {}),
            'source_snapshot_id': digest([snapshot, sources, values]),
            'requirements_revision': session['version'], 'scope_confirmed': True,
            'content_outline': {'reference_template_id': tid, 'section_count': None,
                                'reference_contract': [], 'reference_structure_deferred': True,
                                'reference_question_policy': values['reference_question_policy'],
                                'reference_content_mode': 'layout_only' if values['reference_question_policy'] == 'layout_only' else 'questions'},
            'scoring_intent': {'target_total_score_x100': target, 'deferred_issues': []},
            'layout_preferences': layout_preferences,
            'created_at': datetime.now(timezone.utc).isoformat()}
    frozen = {'spec': spec, 'values': values, 'sources': sources, 'source_state': snapshot,
              'catalogue': nodes, 'structure': structure, 'vision': [],
              'reading_volumes': reading_volumes,
              'understanding_mode': understanding_mode, 'ignored_file_ids': ignored_file_ids,
              'epoch': session_epoch(session), 'material': {'id': material.id, 'title': material.title},
              'material_paths': list(paths), 'material_understanding_epoch': source_epoch}
    frozen['input_hash'] = digest(frozen)
    return frozen
