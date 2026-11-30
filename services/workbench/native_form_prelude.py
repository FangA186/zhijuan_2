"""Finite student fields and edition/grade/score headings, before any question."""
import re

FIELDS=('学校','班级','姓名','学号','考场','考号','座号')
FORM=re.compile(r'('+'|'.join(FIELDS)+r')\s*[:：]\s*(_{2,40})')
COURSE=re.compile(r'(?:20\d{2}版)?(?:人教版|北师大版|苏科版)\s*[·•]?\s*[一二三四五六七八九]年级[上下]册第\d{1,2}[—－-]\d{1,2}章\s*考试(\d{1,3})分钟\s*满分(\d{1,3})分\Z')


def identify_form_prelude(text,structure):
    title=(structure.get('header') or {}).get('title','')
    compact=lambda v:''.join(v.split())
    if title and compact(text)==compact(title):return 'context/title',{}
    matches=list(FORM.finditer(text));end=0
    if matches:
        fields=[]
        for m in matches:
            if text[end:m.start()].strip():return None
            fields.append({'label':m[1],'width':len(m[2])});end=m.end()
        if text[end:].strip() or len(fields)<2 or len({f['label'] for f in fields})!=len(fields):return None
        if [f['label'] for f in fields]!=(structure.get('header') or {}).get('student_fields'):return None
        return 'context/student_field_line',{'public_fields':fields}
    match=COURSE.fullmatch(text)
    header=structure.get('header',{})
    if match and int(match[1])==header.get('duration_minutes') and int(match[2])*100==header.get('total_score_x100'):
        return 'context/course_metrics',{}
    return None


def form_public_value(proof,spec):
    if proof['selector']=='context/student_field_line':
        fields=proof.get('public_fields') or []
        if not 2<=len(fields)<=len(FIELDS) or any(f.get('label') not in FIELDS or type(f.get('width')) is not int or not 2<=f['width']<=40 for f in fields):
            raise ValueError('NATIVE_STUDENT_FIELD_PROOF_INVALID')
        return '\u3000'.join(f['label']+'：'+'_'*f['width'] for f in fields)
    if proof['selector']=='context/course_metrics':
        score,duration=spec.get('total_score_x100'),spec.get('duration_minutes')
        if type(score) is not int or score<=0 or type(duration) is not int or duration<=0:raise ValueError('NATIVE_METRICS_INVALID')
        return f"{spec['grade_label']}{spec['subject_label']}　考试{duration}分钟　满分{score/100:g}分"
    return None
