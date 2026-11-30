"""One numbered stem followed by 2–4 source-proven circled choices."""
import re

PROMPT=re.compile(r'([^/]+)/prompt/(0|[1-9][0-9]?)\Z')
OPTION=re.compile(r'([^/]+)/option/([A-D])/0\Z')
CIRCLES='①②③④'
MARK=re.compile('[①②③④⑤⑥⑦⑧⑨⑩]')
TRAIL=re.compile(r'[ \u00a0\u3000\t]*\Z')


def inline_choice_selectors(value):
    if not isinstance(value,list) or not 3<=len(value)<=5:return False
    first=PROMPT.fullmatch(value[0]) if isinstance(value[0],str) else None
    options=[OPTION.fullmatch(s) if isinstance(s,str) else None for s in value[1:]]
    return bool(first and all(m and m[1]==first[1] for m in options)
        and [m[2] for m in options]==list('ABCD'[:len(options)]))


def source_inline_choices(text,selectors):
    if not inline_choice_selectors(selectors):return None
    marks=list(MARK.finditer(text))
    if [m[0] for m in marks]!=list(CIRCLES[:len(selectors)-1]):
        raise ValueError('NATIVE_INLINE_CHOICE_SOURCE_LABELS_INVALID')
    from .native_printed_labels import MAIN
    stem=text[:marks[0].start()]
    if not MAIN.match(stem) or not stem[MAIN.match(stem).end():].strip():
        raise ValueError('NATIVE_INLINE_CHOICE_NUMBERED_STEM_REQUIRED')
    segments=[]
    for i in range(len(selectors)):
        start=0 if i==0 else marks[i-1].end()
        end=marks[i].start() if i<len(marks) else len(text)
        raw=text[start:end];suffix=TRAIL.search(raw)[0];body=raw[:-len(suffix)] if suffix else raw
        if not body.strip():raise ValueError('NATIVE_INLINE_CHOICE_CONTENT_REQUIRED')
        if i<len(marks) and len(suffix)<2:raise ValueError('NATIVE_INLINE_CHOICE_SPACING_REQUIRED')
        segments.append({'source':body,'prefix':'' if i==0 else marks[i-1][0],'suffix':suffix})
    return segments


def render_inline_choices(text,selectors,consume,labels,numbering_roles=None):
    from .native_printed_labels import preserve_question_label
    from .native_numbering_roles import render_numbering_role
    segments=source_inline_choices(text,selectors);result=[]
    for i,(selector,segment) in enumerate(zip(selectors,segments,strict=True)):
        value=consume(selector,'text')
        if i==0:
            role=(numbering_roles or {}).get(selector)
            value=(render_numbering_role(segment['source'],value,role) if role else
                   preserve_question_label(segment['source'],selector,value,labels or {}))
        elif MARK.search(value) or re.match(r'^\s*[A-D][.．、]',value):
            raise ValueError('NATIVE_INLINE_CHOICE_GENERATED_LABEL_FORBIDDEN')
        result.append(segment['prefix']+value+segment['suffix'])
    return ''.join(result)
