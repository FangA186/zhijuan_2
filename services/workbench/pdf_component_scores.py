"""Printed whole-question and partial scores must reconcile to the saved structure."""
from decimal import Decimal
import re
from services.reference_layout.native_printed_labels import MAIN,SUB

SCORE=re.compile(r'[（(]\s*(\d+(?:\.\d{1,2})?)\s*分\s*[）)]')


def scores_for_structure(structure):
    values={}
    def visit(q):
        children=q.get('children') or []
        value=sum(visit(c) for c in children) if children else q.get('score_x100')
        if type(value) is not int or value<=0:raise ValueError('PDF_SOURCE_SCORE_UNKNOWN')
        values[q['id']]=value;return value
    for s in structure['sections']:
        for q in s['questions']:visit(q)
    return values


def source_scores(text,owner,structure):
    values=scores_for_structure(structure);matches=list(SCORE.finditer(text))
    if not matches:return {}
    if owner not in values:raise ValueError('PDF_PRINTED_SCORE_OWNER_MISSING')
    numbers=[int(Decimal(m[1])*100) for m in matches];total=values[owner]
    label=MAIN.match(text) or SUB.match(text);body=text[label.end():] if label else text
    if len(numbers)==1 and numbers[0]==total:
        return {'printed_scores':{'mode':'whole','owner':owner,'values_x100':numbers}}
    if len(numbers)>1:
        if sum(numbers)!=total:raise ValueError('PDF_PRINTED_PART_SCORES_MISMATCH')
        return {'printed_scores':{'mode':'inline_parts','owner':owner,'values_x100':numbers}}
    match=SCORE.match(body.strip())
    if match and numbers[0]<total:
        return {'printed_scores':{'mode':'leading_part','owner':owner,'values_x100':numbers,'prefix':match[0]}}
    raise ValueError('PDF_PRINTED_SCORE_MISMATCH')


def validate_score_closure(components,furniture,structure):
    totals=scores_for_structure(structure);parts={}
    for row in components:
        p=row.get('printed_scores') or {}
        if p.get('mode') in {'inline_parts','leading_part'}:parts.setdefault(p['owner'],[]).extend(p['values_x100'])
    for row in furniture:
        if row['field']=='score_label':
            p=row['proof'];parts.setdefault(p['owner'],[]).append(p['score_x100'])
    for owner,values in parts.items():
        if sum(values)!=totals.get(owner):raise ValueError('PDF_PRINTED_PART_SCORE_CLOSURE')


def printed_part_values(text):
    return [int(Decimal(m[1])*100) for m in SCORE.finditer(text)]
