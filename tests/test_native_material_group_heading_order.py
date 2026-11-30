"""Only a frozen common composite heading may precede its shared material."""
from copy import deepcopy
import unittest
from services.reference_layout.native_manifest import compile_native_manifest
from services.reference_layout.native_semantics import compile_profile
from tests.test_native_public_renderer import source


def fixture(order=None, *, leaf_heading=False, heading_label_owner=None):
    leaf=lambda owner,label:{'id':owner,'number_label':label,'kind':'short_answer','score_x100':100}
    parent={'id':'q17','number_label':'17','material_group_id':'mat_q17','children':[
        leaf('q17.1','(1)'),{'id':'q17.2','number_label':'(2)','children':[
            leaf('q17.2.1','①'),leaf('q17.2.2','②')]},leaf('q17.3','(3)')]}
    structure={'header':{'title':'test','total_score_x100':400,'duration_minutes':10},'unresolved':[],
        'material_groups':[{'id':'mat_q17','question_ids':['q17']}],
        'sections':[{'id':'s','title':'reading','score_x100':400,'questions':[parent]}]}
    atoms={
        'heading':('17．综合问题','q17/prompt/0','question_heading','q17'),
        'material1':('共享材料一','mat_q17/prompt/0','passage',None),
        'material2':('共享材料二','mat_q17/prompt/1','passage',None),
        'leaf1':('(1)第一小题','q17.1/prompt/0','question_heading' if leaf_heading else 'question_stem','q17.1'),
        'subparent':('(2)分支标题','q17.2/prompt/0','question_heading','q17.2'),
        'leaf21':('①分支小题一','q17.2.1/prompt/0','question_stem','q17.2.1'),
        'leaf22':('②分支小题二','q17.2.2/prompt/0','question_stem','q17.2.2'),
        'leaf3':('(3)第三小题','q17.3/prompt/0','question_stem','q17.3')}
    if heading_label_owner:
        atoms['heading']=('(1)小题冒作共同标题','q17/prompt/0','question_heading',heading_label_owner)
    order=order or ['heading','material1','material2','leaf1','subparent','leaf21','leaf22','leaf3']
    values=[atoms[name] for name in order]
    raw=source(*(text for text,_,_,_ in values))
    bindings=[{'paragraph_id':f'xml-p{i}','action':'replace','selectors':[selector],'images':{}}
              for i,(_,selector,_,_) in enumerate(values,1)]
    roles=[{'selector':selector,'role':role,'label_owner_id':owner} for _,selector,role,owner in values]
    manifest=compile_native_manifest(raw,structure,bindings)
    return raw,structure,manifest,roles


class MaterialGroupHeadingOrderTests(unittest.TestCase):
    def test_actual_frozen_parent_shape_heading_then_material_then_four_leaves_is_valid(self):
        args=fixture();before=deepcopy(args[1:])
        profile=compile_profile(*args)
        self.assertEqual(profile['components']['q17/prompt/0']['source_order'],1)
        self.assertEqual(profile['components']['mat_q17/prompt/1']['source_order'],3)
        self.assertEqual(args[1:],before)

    def test_leaf_before_material_remains_invalid(self):
        with self.assertRaisesRegex(ValueError,'MATERIAL_ORDER_INVALID'):
            compile_profile(*fixture(['heading','leaf1','material1','material2','subparent','leaf21','leaf22','leaf3']))

    def test_late_common_parent_heading_has_specific_failure(self):
        with self.assertRaisesRegex(ValueError,'GROUP_HEADING_ORDER_INVALID'):
            compile_profile(*fixture(['material1','heading','material2','leaf1','subparent','leaf21','leaf22','leaf3']))

    def test_subset_parent_heading_before_material_is_still_a_dependent(self):
        with self.assertRaisesRegex(ValueError,'MATERIAL_ORDER_INVALID'):
            compile_profile(*fixture(['heading','subparent','material1','material2','leaf1','leaf21','leaf22','leaf3']))

    def test_leaf_heading_cannot_claim_the_common_ancestor_exception(self):
        with self.assertRaisesRegex(ValueError,'MATERIAL_ORDER_INVALID'):
            compile_profile(*fixture(['heading','leaf1','material1','material2','subparent','leaf21','leaf22','leaf3'],leaf_heading=True))

    def test_parent_owner_with_leaf_printed_label_cannot_hide_early_leaf(self):
        with self.assertRaisesRegex(ValueError,'MATERIAL_ORDER_INVALID'):
            compile_profile(*fixture(heading_label_owner='q17.1'))

    def test_parent_stem_is_not_an_exempt_group_heading(self):
        raw,structure,manifest,roles=fixture()
        roles[0]['role']='question_stem'
        with self.assertRaisesRegex(ValueError,'MATERIAL_ORDER_INVALID'):
            compile_profile(raw,structure,manifest,roles)

    def test_bounded_diagnostics_and_compiler_share_heading_order_policy(self):
        from services.workbench.native_binding_diagnostics import binding_diagnostics
        from services.workbench.native_proposal import strict_proposal
        for order,expected in [(None,None),
                (['material1','heading','material2','leaf1','subparent','leaf21','leaf22','leaf3'],
                 'NATIVE_SEMANTIC_GROUP_HEADING_ORDER_INVALID'),
                (['heading','subparent','material1','material2','leaf1','leaf21','leaf22','leaf3'],
                 'NATIVE_SEMANTIC_MATERIAL_ORDER_INVALID')]:
            raw,structure,manifest,roles=fixture(order)
            candidate=strict_proposal({'bindings':manifest['entries'],'asset_semantics':{}})
            candidate['component_roles']=deepcopy(roles)
            result=binding_diagnostics(raw,structure,candidate)
            order_errors=[row['code'] for row in result['failures'] if row['code'] in {
                'NATIVE_SEMANTIC_GROUP_HEADING_ORDER_INVALID','NATIVE_SEMANTIC_MATERIAL_ORDER_INVALID'}]
            self.assertEqual(order_errors,[expected] if expected else [])
