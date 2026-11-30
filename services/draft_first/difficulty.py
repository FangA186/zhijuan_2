"""Validate teacher-selected difficulty and resolve preset percentages."""

PRESETS = {
    'easy': (70, 25, 5),
    'medium': (50, 30, 20),
    'hard': (30, 40, 30),
    'competition': (10, 30, 60),
}
TIERS = ('basic', 'medium', 'advanced')


def normalize_difficulty(values):
    level = values.get('difficulty_level', 'medium')
    if not isinstance(level, str) or level not in {*PRESETS, 'custom'}:
        raise ValueError('请选择有效的试卷难度')
    preset = dict(zip(TIERS, PRESETS[level], strict=True)) if level in PRESETS else None
    if 'difficulty_distribution' not in values and preset is not None:
        distribution = preset
    else:
        distribution = values.get('difficulty_distribution')
        if (not isinstance(distribution, dict) or set(distribution) != set(TIERS)
                or any(type(part) is not int or not 0 <= part <= 100 for part in distribution.values())
                or sum(distribution.values()) != 100):
            raise ValueError('基础、中档、困难比例须为 0–100 的整数，且合计 100%')
        if preset is not None and distribution != preset:
            raise ValueError('难度比例与所选预设不一致')
    return {**values, 'difficulty_level': level, 'difficulty_distribution': dict(distribution)}
