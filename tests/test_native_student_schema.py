from copy import deepcopy
import jsonschema
import pytest
from tools.scoped_output_schema import schema_for_input


def context():
    public={'local_id':'q1','kind':'single_choice','prompt':[{'type':'text','text':'新题'}],
            'options':[{'id':c,'content':[{'type':'text','text':'选项'}]} for c in 'ABCD'],
            'score_x100':200,'material_ids':[],'children':[],'answer_space_lines':0}
    paths=['prompt/0']+[f'option/{c}/0' for c in 'ABCD']
    return {'native_student_contract':True,'output_skeleton':{'public':public},
            'slot':{'kind':'single_choice','native_content_requirements':[
                {'component_path':p,'type':'text','max_characters':5} for p in paths]}}


def test_frozen_native_shape_and_capacity_are_in_actual_wire_schema():
    data=context();schema=schema_for_input('student_author',data)
    jsonschema.validate(data['output_skeleton'],schema)
    for mutation in ('long','extra','option','score'):
        value=deepcopy(data['output_skeleton']);q=value['public']
        if mutation=='long':q['prompt'][0]['text']='超过五字的内容'
        if mutation=='extra':q['prompt'].append({'type':'text','text':'额外'})
        if mutation=='option':q['options'][0]['id']='E'
        if mutation=='score':q['score_x100']=300
        with pytest.raises(jsonschema.ValidationError):jsonschema.validate(value,schema)


def test_diagram_kind_shape_is_narrowed_and_text_cannot_replace_required_figure():
    from services.exam.student_native_diagrams import skeleton
    data=context();requirement={'component_path':'prompt/0','type':'asset','diagram_kind':'scientific',
        'diagram_shape':{'family':'illustration','panel_count':1,'aspect_ratio':2}}
    data['slot']['native_content_requirements'][0]=requirement
    data['output_skeleton']['public']['prompt']=[skeleton(requirement)]
    schema=schema_for_input('student_author',data)
    jsonschema.validate(data['output_skeleton'],schema)
    data['output_skeleton']['public']['prompt']=[{'type':'text','text':'不能代替配图'}]
    with pytest.raises(jsonschema.ValidationError):jsonschema.validate(data['output_skeleton'],schema)
