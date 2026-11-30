"""Project only answer-free physical contracts from a validated PDF component map."""
from copy import deepcopy


def attach_pdf_requirements(slot,binding):
    result=deepcopy(slot)
    def visit(item):
        target=item.get('material_group_id') if item.get('kind')=='material_group' else item.get('template_slot_id')
        rows=[r for r in binding['components'] if r['template_target']==target]
        if not rows:raise ValueError('PDF_COMPONENT_SLOT_UNBOUND')
        requirements=[]
        for row in rows:
            r={'component_path':row['component_path'],'type':row['type'],'source_container':'inline',
                'capacity_policy':'preserve_container_no_truncation','role':row['semantic_role'],
                'max_characters':row.get('max_characters'),'table_coordinates':None,'printed_label':None}
            if row['type']=='text':
                style=row.get('style') or {}
                r['native_text_frame']={'width_pt':row['bbox']['width'],'height_pt':row['bbox']['height'],
                    'font_size_pt':style.get('font_size_pt'),'line_height_pt':style.get('line_height_pt')}
            if row.get('numbering_role'):r['numbering_role']=deepcopy(row['numbering_role'])
            if row['type']=='asset':
                r.update(diagram_kind=row['diagram_kind'],diagram_shape=deepcopy(row['diagram_shape']),
                    native_display_frame_points=[row['bbox']['width'],row['bbox']['height']])
                if row.get('source_graphic_geometry'):r['native_diagram_blank_indices']=list(row['source_graphic_geometry']['blank_indices'])
            p=row.get('printed_scores') or {}
            if p.get('mode')=='inline_parts':r['native_printed_score_parts']=list(p['values_x100'])
            requirements.append(r)
        item['native_content_requirements']=requirements
        # The source-fixed template owns physical response lines; no added flow rows.
        item['answer_space_lines']=0
        for child in item.get('child_slots',[]):visit(child)
    visit(result)
    return result
