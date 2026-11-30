"""Empty source grids cannot become new solved pictures or unrelated figures."""
import json,re
from services import diagram_assets
from services.reference_layout.native_blank_grids import hanzi_grid_spec


def validate_grid_contract(value):
    if (not isinstance(value,dict) or set(value)!={'kind','columns','paired_path'} or value['kind'] not in {'hanzi','pinyin'}
            or type(value['columns']) is not int or not 1<=value['columns']<=8
            or not re.fullmatch(r'prompt/\d{1,2}',value['paired_path'])):raise ValueError('NATIVE_BLANK_GRID_CONTRACT_INVALID')
    if value['kind']=='hanzi' and value['columns']!=1:raise ValueError('NATIVE_BLANK_GRID_CONTRACT_INVALID')
    return dict(value)


def grid_pair_matches(public,requirement,requirements):
    contract=validate_grid_contract(requirement['native_blank_grid'])
    try:
        block=public['prompt'][int(requirement['component_path'].split('/')[1])]
        paired=public['prompt'][int(contract['paired_path'].split('/')[1])]
        if block['type']!='asset' or paired['type']!='text':return False
        if not diagram_assets.diagram_asset_matches(block['asset_id'],block['alt']):return False
        spec=json.loads((diagram_assets.ASSET_DIR/(block['asset_id']+'.json')).read_text())['spec']
        if contract['kind']=='hanzi':return spec==hanzi_grid_spec()
        text=paired['text'];r=next(r for r in requirements if r['component_path']==contract['paired_path'])
        if r.get('numbering_role'):
            from services.reference_layout.native_numbering_roles import check_generated_numbering
            text=check_generated_numbering(text,r['numbering_role'])
        return spec.get('kind')=='pinyin' and spec.get('blank_count')==contract['columns'] and spec.get('syllables')==text.split()
    except (ValueError,OSError,KeyError,TypeError,IndexError,StopIteration):return False
