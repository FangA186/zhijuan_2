"""Probe the effective generation target, not isolated source-owner fragments."""
from copy import deepcopy
import unittest
from services.workbench.structure_repair_shape import shape_diagnostics, validate_shape_closure
from services.workbench.native_requirements import content_requirements
from services.reference_layout.native_semantics_projection import semantic_projection


def record():
    selectors=['parent/prompt/0']
    options=[f'leaf/option/{letter}/0' for letter in 'ABCD']
    entries=[{'paragraph_id':'xml-p1','selectors':selectors,'images':{}},
             {'paragraph_id':'xml-p2','selectors':options,'images':{}}]
    return {'question_slots':{'parent':'source-id:section:slot:1','leaf':'source-id:section:slot:1'},
        'manifest':{'entries':entries},'asset_semantics':{},
        'semantic_profile':{'components':{s:{} for s in selectors+options}}}


class ProjectedShapeTests(unittest.TestCase):
    def test_actual_parent_stem_and_child_options_probe_as_one_valid_target(self):
        value=record();before=deepcopy(value)
        from services.workbench.structure_repair_shape import _legacy_shape_diagnostics
        with self.assertRaisesRegex(ValueError,'PUBLIC_SHAPE_INVALID:leaf:minItems'):
            _legacy_shape_diagnostics(value)  # Exact former algorithm reproduces the false rejection.
        expected=semantic_projection(value['manifest'],value['question_slots'])
        self.assertEqual(len(expected),5)
        self.assertEqual({target for target,path in expected.values()},{'source-id:section:slot:1'})
        self.assertEqual(shape_diagnostics(value),{'missing_atoms':[],'extra_atoms':[]})
        validate_shape_closure(value)
        self.assertEqual(value,before)
        requirements=content_requirements(value['manifest'],value['question_slots'],semantic_profile=value['semantic_profile'])
        self.assertEqual(len(requirements['source-id:section:slot:1']),5)

    def test_missing_parent_stem_still_violates_real_public_prompt_minimum(self):
        value=record();value['manifest']['entries'][0]['selectors']=[]
        with self.assertRaisesRegex(ValueError,'PUBLIC_SHAPE_INVALID:.*minItems'):shape_diagnostics(value)

    def test_projected_sparse_prompt_and_table_atoms_remain_extra_not_silently_filled(self):
        value=record();old='parent/prompt/0';new='parent/prompt/2'
        value['manifest']['entries'][0]['selectors']=[new]
        value['semantic_profile']['components'][new]=value['semantic_profile']['components'].pop(old)
        extra=shape_diagnostics(value)['extra_atoms']
        self.assertEqual(extra,['source-id:section:slot:1/prompt/0','source-id:section:slot:1/prompt/1'])
        with self.assertRaisesRegex(ValueError,'NOT_CLOSED'):validate_shape_closure(value)
        value=record();value['manifest']['entries'][0]['selectors']=[
            'parent/prompt/0/header/0','parent/prompt/0/header/1','parent/prompt/0/cell/0/1']
        value['semantic_profile']['components'].update({s:{} for s in value['manifest']['entries'][0]['selectors']})
        self.assertIn('source-id:section:slot:1/prompt/0/cell/0/0',shape_diagnostics(value)['extra_atoms'])

    def test_duplicate_source_or_projected_option_collision_refuses_bijection(self):
        value=record();value['manifest']['entries'][1]['selectors'].append('leaf/option/A/0')
        with self.assertRaisesRegex(ValueError,'PROJECTION_COLLISION'):shape_diagnostics(value)
        value=record();value['manifest']['entries'][0]['selectors'].append('parent/option/A/0')
        value['semantic_profile']['components']['parent/option/A/0']={}
        with self.assertRaisesRegex(ValueError,'PROJECTION_COLLISION'):shape_diagnostics(value)

    def test_legacy_nonprofile_owner_scoped_contract_remains_strict(self):
        value=record();value.pop('semantic_profile')
        with self.assertRaisesRegex(ValueError,'PUBLIC_SHAPE_INVALID:leaf:minItems'):shape_diagnostics(value)
