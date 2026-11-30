"""Source section captions are public only after every count and score agrees."""
import re


def section_caption(text,structure):
    match=re.fullmatch(r'([一二三四五六七八九十]+)[、.．](选择题|非选择题)[：:]?本(?:题|大题)共?(\d+)小题[，,](?:每小题(\d+)分[，,])?共(\d+)分[。.]?(.*)',text)
    if not match:return None
    ordinal=dict(zip('一二三四五六七八九十',range(1,11))).get(match[1]);sections=structure.get('sections',[])
    if not ordinal or ordinal>len(sections):return None
    section=sections[ordinal-1];questions=section.get('questions',[])
    if int(match[3])!=len(questions) or int(match[5])*100!=section.get('score_x100'):return None
    if match[4] and any(q.get('children') or q.get('score_x100')!=int(match[4])*100 for q in questions):return None
    kinds={q.get('kind') for q in questions}
    choices={'single_choice','multiple_choice'}
    if match[2]=='选择题' and (not kinds or not kinds<=choices):return None
    if match[2]=='非选择题' and kinds&choices:return None
    if match[6] not in {'','在每小题给出的四个选项中，只有一项是符合题目要求的。','在每小题给出的四个选项中,只有一项是符合题目要求的。'}:return None
    return {'section_id':section['id'],'source_caption':text}
