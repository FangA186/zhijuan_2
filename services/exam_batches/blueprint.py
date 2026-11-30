"""Shared blueprint contract and deterministic builder/validator for A/B parallel papers."""
from copy import deepcopy
from services.requirements.catalogue import digest


def validate_shared_blueprint(blueprint: dict, variant_labels: list[str]) -> dict:
    """Validate frozen shared A/B blueprint structure before unlocking child dispatch."""
    if not isinstance(blueprint, dict):
        raise ValueError('共享蓝图必须为对象')
    slots = blueprint.get('slots')
    if not isinstance(slots, list) or not slots:
        raise ValueError('共享蓝图至少包含一个题槽')
    seen_ids = set()
    normalized_slots = []
    for idx, slot in enumerate(slots):
        if not isinstance(slot, dict):
            raise ValueError(f'题槽 #{idx + 1} 格式无效')
        slot_id = str(slot.get('slot_id') or '').strip()
        if not slot_id or slot_id in seen_ids:
            raise ValueError(f'题槽编号缺失或重复: {slot_id}')
        seen_ids.add(slot_id)
        qtype = str(slot.get('question_type') or '').strip()
        objective = str(slot.get('objective') or '').strip()
        if not qtype or not objective:
            raise ValueError(f'题槽 {slot_id} 缺少题型或考查目标')
        hard_score = slot.get('hard_score_x100')
        suggested_score = slot.get('suggested_score_x100')
        for val in (hard_score, suggested_score):
            if val is not None and (type(val) is not int or val <= 0):
                raise ValueError(f'题槽 {slot_id} 分值须为正整数')
        contexts = slot.get('variant_contexts') or {}
        if not isinstance(contexts, dict):
            raise ValueError(f'题槽 {slot_id} 差异情境配置无效')
        normalized_slots.append({
            'slot_id': slot_id,
            'order': idx,
            'question_type': qtype,
            'objective': objective,
            'hard_score_x100': hard_score,
            'suggested_score_x100': suggested_score,
            'target_difficulty': str(slot.get('target_difficulty') or 'medium'),
            'response_format': str(slot.get('response_format') or 'short_answer'),
            'shared_material_id': slot.get('shared_material_id'),
            'variant_contexts': {str(k): str(v) for k, v in contexts.items()},
        })
    result = {
        'schema_version': 1,
        'variant_labels': list(variant_labels),
        'target_total_score_x100': blueprint.get('target_total_score_x100'),
        'scoring_hard_constraint': bool(blueprint.get('scoring_hard_constraint')),
        'shared_materials': deepcopy(blueprint.get('shared_materials') or []),
        'slots': normalized_slots,
    }
    result['blueprint_hash'] = digest(result)
    return result
