"""Verify template-search context against the existing visible textbook catalog."""
from collections.abc import Mapping
import json
from pathlib import Path
import re

from . import curriculum_service

_SPEC = json.loads((Path(__file__).resolve().parents[2] / 'contracts/exam-spec.schema.json').read_text())
_PURPOSES = frozenset(_SPEC['properties']['purpose']['enum'])
_GRADE = re.compile(r'(?:[一二三四五六七八九十]{1,2}年级|高[一二三]|初[一二三四])')


def validate_search_purpose(value: str) -> str:
    if not isinstance(value, str) or value not in _PURPOSES:
        raise ValueError('考试用途不在当前支持范围')
    return value


def _text(value: Mapping, key: str) -> str:
    text = value.get(key)
    if not isinstance(text, str) or not text.strip():
        raise ValueError(f'教材检索条件缺少{key}')
    return text.strip()


def _match(supplied: str, identifier: str, name: str, label: str):
    if not name or supplied not in {identifier, name} - {''}:
        raise ValueError(f'所选{label}与真实教材目录不一致')


def _teacher_grade(material, supplied: str) -> tuple[str | None, str]:
    """An untagged book does not acquire a fabricated source-grade label."""
    for other in curriculum_service.repo.get_all_materials():
        same_stage = (other.stage_id == material.stage_id if material.stage_id
                      else other.stage_name == material.stage_name)
        if (same_stage and other.is_visible and _GRADE.fullmatch(other.grade_name)
                and supplied in {other.grade_id, other.grade_name} - {''}):
            return other.grade_id or None, other.grade_name
    if material.stage_name == '高中' and supplied in {'高一', '高二', '高三'}:
        return None, supplied
    raise ValueError('教材未标注年级，且无法核对本次教师选择的目标年级')


def validate_search_context(value: Mapping) -> dict:
    if not isinstance(value, Mapping):
        raise ValueError('必须提供教材检索上下文')
    textbook_id = _text(value, 'textbook_id')
    material = curriculum_service.repo.get_material_by_id(textbook_id)
    if material is None or not material.is_visible:
        raise ValueError('教材不存在或未公开开放')
    supplied_subject, supplied_grade, supplied_volume = (_text(value, key) for key in ('subject', 'grade', 'volume'))
    _match(supplied_subject, material.subject_id, material.subject_name, '学科')
    has_grade = bool(_GRADE.fullmatch(material.grade_name))
    warnings = []
    if has_grade:
        _match(supplied_grade, material.grade_id, material.grade_name, '年级')
        grade_id, grade = material.grade_id or None, material.grade_name
    else:
        grade_id, grade = _teacher_grade(material, supplied_grade)
        warnings.append('教材目录未标注适用年级，本次年级由教师选择，适用性待核对')
    # Some high-school catalog nodes use the grade dimension for book volume.
    volume_id = material.term_id or (material.grade_id if not has_grade else '')
    volume = material.term_name or (material.grade_name if not has_grade else '')
    _match(supplied_volume, volume_id, volume, '册次')
    stage_code = next((code for name, code in (('小学', 'primary'), ('初中', 'junior'), ('高中', 'senior'))
                       if material.stage_name.startswith(name)), None)
    if stage_code is None:
        raise ValueError('教材所属学段不在当前支持范围')
    generation = material.dims.get('zxxxjjc', {}).get('name') or None
    if generation is None:
        warnings.append('教材目录未标注新旧教材，不能据此宣称新旧版本精确匹配')
    return {
        'textbook_id': material.id, 'textbook_title': material.title,
        'stage_id': material.stage_id, 'stage': material.stage_name, 'stage_code': stage_code,
        'subject_id': material.subject_id, 'subject': material.subject_name,
        'grade_id': grade_id, 'grade': grade,
        'textbook_grade': material.grade_name if has_grade else None,
        'grade_match': 'exact' if has_grade else 'teacher_selected_unverified',
        'edition_id': material.edition_id, 'edition': material.edition_name,
        'volume_id': volume_id, 'volume': volume,
        'textbook_generation': generation, 'match_warnings': warnings,
    }
