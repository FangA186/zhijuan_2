"""Compile printed prefixes from source, while checking their structural owner."""
import re
from services.reference_layout.native_printed_labels import MAIN,SUB,CIRCLED,identity
from services.reference_layout.native_numbering_roles import compile_numbering_role


def numbering_facts(row,structure):
    questions={};descendants={}
    def visit(q):
        questions[q['id']]=q;members={q['id']}
        for child in q.get('children',[]):members.update(visit(child))
        descendants[q['id']]=members;return members
    for section in structure['sections']:
        for question in section['questions']:visit(question)
    groups={g['id']:set().union(*(descendants[q] for q in g['question_ids'])) for g in structure.get('material_groups',[])}
    text=row['source_text'];owner=row['owner'];label=row.get('label_owner_id');path=row['component_path']
    if path.startswith('option/'):
        match=re.match(r'^\s*([A-D])[.．、]\s*',text)
        if match:
            if match[1]!=path.split('/')[1]:raise ValueError('PDF_COMPONENT_OPTION_LABEL_CHANGED')
            return {'printed_option_prefix':match[0],'source_body':text[match.end():]}
        if path.endswith('/0'):raise ValueError('PDF_COMPONENT_OPTION_LABEL_MISSING')
        return {'source_body':text}
    enumeration=CIRCLED.match(text) or SUB.match(text)
    if enumeration and row['semantic_role']=='passage' and not label:
        role='circled' if CIRCLED.match(text) else 'subquestion'
        return {'numbering_role':{'role':role,'label_owner_id':owner,
            'identity':list(identity(enumeration[1])),'source_prefix':enumeration[1]},'source_body':text[enumeration.end():]}
    if label:
        permitted=label==owner or label in groups.get(owner,set()) or (
            row['semantic_role']=='question_heading' and owner in descendants.get(label,set()))
        if label not in questions or not permitted:raise ValueError('PDF_COMPONENT_NUMBER_OWNER_CHANGED')
        role=compile_numbering_role(text,label,questions)
        normalization={}
        if role is None and row['semantic_role'] in {'question_stem','question_heading'}:
            wanted=identity(questions[label].get('number_label'))
            prefix=re.match(r'^\s*'+re.escape(wanted[1])+r'\.(?=\d)',text) if wanted and wanted[0]=='main' else None
            if prefix:
                text=text[:prefix.end()]+' '+text[prefix.end():]
                role=compile_numbering_role(text,label,questions);normalization={'numbering_source_text':text}
        if role is None:raise ValueError('PDF_COMPONENT_NUMBER_SOURCE_UNPROVEN')
        match=MAIN.match(text) or SUB.match(text) or CIRCLED.match(text)
        return {'numbering_role':role,'source_body':text[match.end():],**normalization}
    if (MAIN.match(text) or SUB.match(text)) and row['semantic_role'] in {'question_stem','question_heading'}:
        raise ValueError('PDF_COMPONENT_NUMBER_BINDING_REQUIRED')
    return {'source_body':text}
