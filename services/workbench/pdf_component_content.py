"""Public-only values for source-bound PDF components; no original question reuse."""
from services.reference_layout.native_numbering_roles import check_generated_numbering,render_numbering_role
from services.reference_layout.native_score_labels import question_scores,restore_score
from services.reference_layout.native_public import public_atoms


def component_values(binding,questions,structure):
    public_atoms(questions)  # Full public schema and unique identity validation.
    targets={}
    def visit(q):
        target=q.get('material_group_id') if q['kind']=='material_group' else q.get('template_slot_id')
        if not target or target in targets:raise ValueError('PDF_PUBLIC_TARGET_DUPLICATE_OR_MISSING')
        targets[target]=q
        for child in q['children']:visit(child)
    for question in questions:visit(question)
    needed={c['template_target'] for c in binding['components']}
    if set(targets)!=needed:raise ValueError('PDF_PUBLIC_TARGET_COVERAGE_CHANGED')
    aliases={owner:targets[target]['local_id'] for owner,target in binding['question_slots'].items() if target in targets}
    scores=question_scores(questions,aliases,structure);values={};consumed=set()
    for row in binding['components']:
        q=targets[row['template_target']];parts=row['component_path'].split('/')
        try:
            blocks=q['prompt'] if parts[0]=='prompt' else next(o['content'] for o in q['options'] if o['id']==parts[1])
            block=blocks[int(parts[-1])]
        except (IndexError,KeyError,StopIteration,ValueError) as exc:raise ValueError('PDF_PUBLIC_COMPONENT_MISSING') from exc
        key=(q['local_id'],row['component_path'])
        if key in consumed or block['type']!=row['type']:raise ValueError('PDF_PUBLIC_COMPONENT_TYPE_OR_DUPLICATE')
        consumed.add(key)
        if row['type']=='text':
            value=block['text']
            if row.get('numbering_role'):value=render_numbering_role(row.get('numbering_source_text',row['source_text']),value,row['numbering_role'])
            elif row.get('printed_option_prefix'):
                import re
                match=re.match(r'^\s*([A-D])[.．、]\s*',value)
                if match:
                    if match[1]!=parts[1]:raise ValueError('PDF_PUBLIC_OPTION_LABEL_CHANGED')
                    value=value[match.end():]
                value=row['printed_option_prefix']+value
            printed=row.get('printed_scores') or {}
            if printed.get('mode')=='inline_parts':
                from .pdf_component_scores import printed_part_values
                if printed_part_values(value)!=printed['values_x100']:raise ValueError('PDF_PUBLIC_PART_SCORES_CHANGED')
            elif printed.get('mode')=='leading_part':
                if not value.startswith(printed['prefix']):value=printed['prefix']+value
            else:value=restore_score(row['source_text'],value,row.get('label_owner_id') or row['owner'],scores)
            values[row['id']]=value
        else:values[row['id']]=block
    expected={(q['local_id'],f'prompt/{i}') for q in targets.values() for i in range(len(q['prompt']))}
    expected.update((q['local_id'],f"option/{o['id']}/{i}") for q in targets.values() for o in q['options'] for i in range(len(o['content'])))
    if consumed!=expected:raise ValueError('PDF_PUBLIC_COMPONENT_NOT_CONSUMED')
    return values


def furniture_text(row,spec,structure):
    field=row['field'];proof=row['proof']
    if field=='score_label':return proof.get('source_caption') or f"（{proof['score_x100']/100:g}分）"
    if field=='title':return spec['title']
    if field=='response_placeholder':return proof['placeholder']
    if field=='exam_notice':return '课堂练习' if spec.get('purpose')=='practice' else '考试材料'
    if field=='subject':return spec['subject_label']
    if field=='exam_metrics':
        header=structure.get('header',{})
        if (proof.get('source_caption') and spec['total_score_x100']==header.get('total_score_x100')
                and spec['duration_minutes']==header.get('duration_minutes')):
            return proof['source_caption']
        count=sum(len(s['questions']) for s in structure['sections'])
        return f"（全卷{len(structure['sections'])}个大题，共{count}个小题，共{proof['logical_total']}页；满分{spec['total_score_x100']/100:g}分，考试用时{spec['duration_minutes']}分钟）"
    if field=='notice':return '\n'.join(proof['source_lines']) if proof.get('source_lines') else proof.get('prefix','')+proof['notice']
    if field=='footer':
        if proof.get('source_caption') and spec['subject_label']=='道德与法治':return proof['source_caption']
        return f"{spec['subject_label']}试卷·第{proof['logical_page']}页（共{proof['logical_total']}页）"
    if field=='section_heading':return '\n'.join(proof['source_lines']) if proof.get('source_lines') else proof['source_caption']
    raise ValueError('PDF_PUBLIC_FURNITURE_FIELD_UNSUPPORTED')
