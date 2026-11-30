"""Freeze draft-first inputs without entering the legacy scored Spec contract."""
from datetime import datetime, timezone
from services.requirements.catalogue import catalogue, digest
from services.requirements.input import session_epoch
from services.requirements.selected_curriculum import selected_context, selected_sources
from services.requirements.sources import collect_sources
from services.requirements.source_state import source_state


def _reference_docx(structure):
    """Return converted-DOCX bytes plus trusted source refs for the native reference original.

    Returns a read_status diagnostic for unavailable references. Missing source,
    unsupported formats and infrastructure read failures remain distinguishable.
    """
    if (structure or {}).get('frozen_docx_ref'):
        from services.exam_batches.frozen_snapshot import read_frozen_reference_docx
        return read_frozen_reference_docx(structure)
    template_id = (structure or {}).get('template_id')
    if not template_id:
        return None, None
    try:
        from services.template_documents.repository import TemplateDocumentRepository
        from services.template_search.storage import TemplateFileStore
        repo = TemplateDocumentRepository()
        revision = repo.get_source_revision(template_id)
        bundle = repo.get_source_bundle(template_id) or {}
    except Exception:
        return None, {"read_status": "READ_FAILED"}
    docx = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    for asset in bundle.get('assets', []):
        if asset.get('role') == 'original' and asset.get('media_type') == docx and asset.get('storage_key'):
            try:
                data = TemplateFileStore().read(asset['storage_key'])
            except Exception:
                return None, {"read_status": "READ_FAILED"}
            from hashlib import sha256
            actual_hash = sha256(data).hexdigest()
            if asset.get('sha256') and asset['sha256'] != actual_hash:
                return None, {'read_status': 'READ_FAILED'}
            origin = asset.get('original_input_ref') or {}
            refs = {'template_id': template_id, 'source_revision': revision,
                    'original_sha256': origin.get('sha256') or asset.get('original_sha256'),
                    'original_asset_id': origin.get('asset_id'), 'converted_asset_id': asset.get('asset_id'),
                    'converted_sha256': actual_hash,
                    'original_media_type': origin.get('media_type') or asset.get('converted_from') or asset.get('media_type'),
                    'converter_version': asset.get('converter_version')}
            return data, refs
    from .legacy_doc_source import read_legacy_reference_docx
    data, legacy_refs = read_legacy_reference_docx(bundle, template_id, revision, TemplateFileStore())
    if data is not None or legacy_refs is not None:
        return data, legacy_refs
    return None, {"read_status": "UNSUPPORTED" if bundle.get("assets") else "UNKNOWN"}


def _resolve_region(value):
    """Accept the trusted region object or the UI's city label string; never guess."""
    from services.regions import DATA_VERSION, list_regions, validate_region
    if isinstance(value, dict):
        return validate_region(value)
    clean = str(value or '').strip()
    if not clean:
        raise ValueError('请先选择省份和城市')
    matches = [(province['code'], city['code'])
               for province in list_regions()['provinces'] for city in province['cities']
               if clean in (city['name'], province['name'] + city['name'])]
    if len(matches) != 1:
        raise ValueError('目标地区未提供或无法唯一匹配，请填写完整省市')
    province_code, city_code = matches[0]
    return {'province_code': province_code, 'city_code': city_code, 'data_version': DATA_VERSION}


def _values(session, values, curriculum):
    allowed = {'curriculum_selection_hash', 'title', 'region', 'duration_minutes', 'purpose',
               'material_id', 'taught_scope', 'target_total_score_x100', 'reference_question_policy',
               'content_requirements', 'style_preference', 'duration_sources_hash', 'difficulty_level',
               'difficulty_distribution', 'question_styles', 'paper_delivery', 'listening_config'}
    if set(values) - allowed:
        raise ValueError('初稿表单含不支持的字段')
    if 'style_preference' in values:
        pref = values.get('style_preference')
        if pref is not None and (not isinstance(pref, str) or len(pref) > 3000):
            raise ValueError('出题偏好格式无效或超过3000字')
        values = {**values, 'style_preference': (pref or '').strip()}
    from .difficulty import normalize_difficulty
    values = normalize_difficulty(values)
    from .question_styles import normalize_styles
    values['question_styles'] = normalize_styles(values.get('question_styles'))
    from .paper_delivery import normalize_paper_only
    normalize_paper_only(values)
    config = values.get('listening_config')
    if config is not None:
        allowed_reads = {'sentence_read_count', 'dialogue_read_count', 'passage_read_count'}
        if not isinstance(config, dict) or set(config) - allowed_reads:
            raise ValueError('听力朗读遍数设置无效')
        if any(type(value) is not int or not 1 <= value <= 3 for value in config.values()):
            raise ValueError('听力朗读遍数须为1至3的整数')
    if not isinstance(values.get('title'), str) or not values['title'].strip():
        raise ValueError('请填写试卷标题')
    if values.get('purpose') not in {'diagnosis', 'formal', 'practice', 'review'}:
        raise ValueError('请选择考试用途')
    if type(values.get('duration_minutes')) is not int or not 1 <= values['duration_minutes'] <= 1440:
        raise ValueError('请填写有效考试时长')
    from services.workbench.duration_sources import validate_choice
    if not session["state"].get("material_understanding"):
        validate_choice(session, values)
    region = _resolve_region(values.get('region'))
    selection = session['state'].get('curriculum_selection')
    primary = selection['textbooks'][0] if selection else None
    material_id = values.get('material_id') or (primary or {}).get('material_id')
    if curriculum is None:
        raise ValueError('请选择当前可用教材')
    material = curriculum.repo.get_material_by_id(material_id)
    if not material or not material.is_visible:
        raise ValueError('请选择当前可用教材')
    return {**values, 'title': values['title'].strip(), 'region': region,
            'material_id': material.id}, material, selection


def prepare_draft_input(session, values, *, curriculum=None):
    if curriculum is None:
        from services.curriculum import curriculum_service
        curriculum = curriculum_service
    if session['state'].get('material_understanding'):
        from services.material_understanding.draft_input import prepare
        return prepare(session, values, curriculum)
    values, material, selection = _values(session, values, curriculum)
    if selection:
        values['curriculum_selection_hash'] = selection['selection_hash']
        selected = selected_context(session, values, curriculum)
        nodes = selected['catalogue']
        values['taught_scope'] = {'topics': list(selection['allowed_leaf_ids'])}
    else:
        raw = values.get('taught_scope') or {}
        if not isinstance(raw.get('topics'), list) or not raw['topics']:
            raise ValueError('请填写范围原文')
        nodes = catalogue(curriculum.repo.get_chapter_tree(material.id) or [])
        selected = None
    snapshot = source_state(session)
    latest_message=session['state'].get('requirements_message_id')
    effective_session={**session,'messages':[m for m in session.get('messages',[]) if not latest_message or not m['id'].startswith('draft-requirements:') or m['id']==latest_message]}
    sources = collect_sources(effective_session, values)
    from .layout_only_input import confirmed_requirements
    sources += confirmed_requirements(values)
    if selected:
        sources += selected_sources(selected)
    structure = session['state'].get('structure')
    outline = session['state'].get('mineru_outline')
    if outline and not structure:
        if values.get('reference_question_policy') != 'layout_only':
            raise ValueError('此参考卷仅确认了版式栏目，请确认沿用版式，由 AI 安排新卷题型和题量。')
        structure = {'template_id':outline['template_id'], 'header':{}, 'layout':{},
                     'sections':[{'title':h,'questions':[]} for h in outline['headings']], 'unresolved':[]}
    if not structure:
        raise ValueError('参考卷结构尚未就绪')
    from .reference_policy import prepare_reference_contract
    question_policy = values.get('reference_question_policy', 'strict')
    contract = prepare_reference_contract(structure, question_policy)
    from services.requirements.vision import manifest
    vision = manifest(session, batch_pdf=True)
    if source_state(session) != snapshot:
        raise ValueError("补充资料读取期间发生变化，请重新确认")
    target = values.get('target_total_score_x100')
    if target is not None and (type(target) is not int or target <= 0):
        raise ValueError('目标总分须为正整数或未定')
    docx_bytes, layout_refs = _reference_docx(structure)
    from .reading_volume import reference_reading_volumes
    reading_volumes = reference_reading_volumes(docx_bytes)
    from .layout_profile import build_layout_preferences
    layout_preferences = build_layout_preferences(structure, docx_bytes=docx_bytes,
                                                  source_refs=layout_refs)
    from .paper_delivery import freeze_delivery
    delivery = freeze_delivery(session, values, structure)
    spec = {'schema_version': 1, 'exam_id': session['exam_id'], 'mode': 'draft_first_v1',
            'revision': session['version'], 'title': values['title'], 'region': values['region'],
            'duration_minutes': values['duration_minutes'], 'purpose': values['purpose'],
            'difficulty_level': values['difficulty_level'],
            'difficulty_distribution': values['difficulty_distribution'],
            'question_styles': values['question_styles'], 'paper_delivery': delivery,
            **({'style_preference': values['style_preference']} if values.get('style_preference') else {}),
            **({'listening_config': values['listening_config']} if values.get('listening_config') else {}),
            'curriculum_selection': selected or {}, 'source_snapshot_id': digest([snapshot, sources, vision, delivery, values['question_styles']]),
            'requirements_revision': session['version'], 'scope_confirmed': True, 'content_outline': {
                'reference_template_id': structure.get('template_id'),
                'section_count': len(structure.get('sections', [])),
                'reference_contract': contract, 'reference_question_policy': question_policy,
                'reference_content_mode': 'layout_only' if question_policy == 'layout_only' else 'questions'},
            'scoring_intent': {'target_total_score_x100': target, 'deferred_issues': []},
            'layout_preferences': layout_preferences,
            'created_at': datetime.now(timezone.utc).isoformat()}
    frozen = {'spec': spec, 'values': values, 'sources': sources, 'source_state': snapshot,
              'catalogue': nodes, 'structure': structure, 'vision': vision,
              'reading_volumes': reading_volumes,
              'epoch': session_epoch(session), 'material': {'id': material.id, 'title': material.title}}
    frozen['input_hash'] = digest(frozen)
    return frozen
