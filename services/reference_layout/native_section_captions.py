"""Keep source section ordinals and verified percentage score captions in new headings."""
import re
from .native_printed_labels import CHINESE_MAIN,identity

TAIL=re.compile(r'([（(](\d+(?:\.\d+)?)%[，,]每(?:题|组|空|字)(\d+(?:\.\d+)?)%[）)])\s*$')


def restore_section_caption(source,rendered,structure):
    prefix=CHINESE_MAIN.match(source);tail=TAIL.search(source)
    if not prefix or not tail:return rendered
    index=int(identity(prefix[1])[1])-1;sections=structure.get('sections',[])
    if not 0<=index<len(sections):raise ValueError('NATIVE_SECTION_ORDINAL_UNKNOWN')
    total=structure.get('header',{}).get('total_score_x100');score=sections[index].get('score_x100')
    if type(total) is not int or total<=0 or type(score) is not int or abs(score/total*100-float(tail[2]))>.0001:
        raise ValueError('NATIVE_SECTION_PERCENT_SCORE_MISMATCH')
    body=rendered.strip();provided=CHINESE_MAIN.match(body)
    if provided:
        if identity(provided[1])!=identity(prefix[1]):raise ValueError('NATIVE_GENERATED_SECTION_ORDINAL_CHANGED')
        body=body[provided.end():]
    present=TAIL.search(body)
    if present:
        if present[1]!=tail[1]:raise ValueError('NATIVE_GENERATED_SECTION_SCORE_CHANGED')
        body=body[:present.start()].rstrip()
    if not body:raise ValueError('NATIVE_SECTION_HEADING_BODY_REQUIRED')
    return prefix[1]+body+' '+tail[1]


def verified_writing_caption(source, structure):
    """A standalone writing-section label is metadata, not the preceding leaf score."""
    from decimal import Decimal
    from services.workbench.template_binding import _SOURCE_KIND_MAP
    match = re.fullmatch(r'\s*(书面表达|写作|作文)\s*[（(]\s*(\d+(?:\.\d{1,2})?)\s*分\s*[）)]\s*', source)
    if not match: return None
    candidates=[]
    for section in structure.get('sections',[]):
        questions=section.get('questions') or []
        if questions and all(not q.get('children') and _SOURCE_KIND_MAP.get(q.get('kind'),q.get('kind'))=='essay' for q in questions):
            candidates.append(sum(q['score_x100'] for q in questions))
    if len(candidates)!=1 or int(Decimal(match[2])*100)!=candidates[0]:
        raise ValueError('NATIVE_WRITING_SECTION_SCORE_UNPROVEN')
    return f'{match[1]}（{match[2]}分）'
