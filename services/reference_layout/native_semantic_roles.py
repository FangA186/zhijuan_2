"""One source-owner role contract shared by semantic input and admission."""
ROLES = {'reading_instruction', 'material_title', 'passage', 'question_heading',
         'question_stem', 'diagram', 'response_blank', 'option', 'table_header', 'row_label', 'table_cell', 'rating'}
MATERIAL_ROLES = {'reading_instruction', 'material_title', 'passage'}
TABLE_ROLES = {'table_header', 'row_label', 'table_cell', 'rating'}


def owner_roles(is_material, kind='text'):
    if kind == 'image':
        return {'diagram'}
    return (MATERIAL_ROLES | TABLE_ROLES | {'response_blank'} if is_material
            else ROLES - MATERIAL_ROLES - {'diagram'})


def owner_role_contract(structure, owners):
    groups = {item['id'] for item in structure.get('material_groups', [])}
    return {owner: {'owner_kind': 'shared_material' if owner in groups else 'question',
                   'text_roles': sorted(owner_roles(owner in groups)),
                   'image_roles': sorted(owner_roles(owner in groups, 'image'))}
            for owner in owners}
