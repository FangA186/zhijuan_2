"""Current grade, subject and unit labels for source template fields."""
import re

NUMBER = r'[〇零一二三四五六七八九十百两\d]+'
UNIT = re.compile(rf'第\s*({NUMBER}(?:\s*[、,，]\s*{NUMBER})*)\s*单元')


def grade_subject(spec):
    for book in (spec.get('curriculum_selection') or {}).get('textbooks') or []:
        dims = book.get('dims') or {}
        grade = (dims.get('zxxnj') or {}).get('name') or ''
        subject = (dims.get('zxxxk') or {}).get('name') or ''
        if grade or subject:
            return grade, subject
    return '', ''


def unit_text(title):
    units = [unit for group in UNIT.findall(title or '') for unit in re.findall(NUMBER, group)]
    return '、'.join(f'第{unit}单元' for unit in dict.fromkeys(units))
