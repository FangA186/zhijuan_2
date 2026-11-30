"""Project explicit session requirements and source facts without invented defaults."""
import re

SUBJECTS = ('道德与法治', '语文', '数学', '英语', '物理', '化学', '历史', '地理', '生物')
GRADES = tuple(f'{n}年级' for n in '一二三四五六七八九') + ('高一', '高二', '高三')


def known_facts(data, spec, structure, workflow=None):
    state = data.get('state') or {}
    header = (structure or {}).get('header') or {}
    layout = (structure or {}).get('layout') or {}
    title = header.get('title') or ''
    source = {key: header.get(key) for key in ('title', 'total_score_x100', 'duration_minutes')}
    source.update({key: layout.get(key) for key in ('paper_size', 'columns', 'font_size_pt')})
    source['subject_label'] = next((s for s in SUBJECTS if s in title), None)
    source['grade_label'] = next((g for g in GRADES if g in title), None)
    names = [str(f.get('name') or '') for f in data.get('files') or [] if f.get('kind') == 'original']
    if not source['subject_label']:
        source['subject_label'] = next((s for s in SUBJECTS if any(s in name for name in names)), None)
    if not source['grade_label']:
        source['grade_label'] = next((g for g in GRADES if any(g in name for name in names)), None)
    source['module'] = next((m for m in ('上册', '下册', '全册') if m in title), None)
    # A source location describes the reference, never the teacher's target region.
    result = {k: v for k, v in source.items() if v is not None and v != ''}
    allowed = {'title', 'subject_label', 'grade_label', 'stage', 'stage_year', 'textbook', 'material_id',
               'module', 'region', 'taught_scope', 'purpose', 'curriculum_system', 'duration_minutes',
               'total_score_x100', 'paper_size', 'columns', 'font_size_pt', 'difficulty_level'}
    for values in (spec or {}, state.get('known_values') or {}, state.get('draft') or {},
                   (state.get('workflow') or {}).get('draft') or {}, (workflow or {}).get('draft') or {}):
        result.update({k: v for k, v in values.items() if k in allowed and v is not None and v != ''})
    if not result.get('purpose') and title:
        if any(key in title for key in ('期中', '期末', '月考', '联考', '模拟', '调研')):
            result['purpose'] = 'formal'
        elif '复习' in title:
            result['purpose'] = 'review'
        elif any(key in title for key in ('作业', '练习', '检测', '诊断')):
            result['purpose'] = 'practice'
    region = result.get('region')
    if isinstance(region, dict):
        from services.regions.catalog import get_region
        try:
            trusted = get_region(region.get('province_code'), region.get('city_code'))
            result['region_label'] = trusted['province_name'] + trusted['city_name']
        except ValueError:
            pass
    return result
