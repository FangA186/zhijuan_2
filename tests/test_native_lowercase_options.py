"""Source lowercase option IDs retain exact case through author and native render."""
from io import BytesIO
import unittest
from docx import Document
from services.reference_layout.native_selectors import selector_atoms, source_option_layout
from services.reference_layout.native_manifest import compile_native_manifest, native_source_inventory
from services.reference_layout.native_render import render_native_public
from services.exam.student_generation_skeleton import apply_shape
from services.exam.student_generation_input import author_slot
from services.hermes_adapter.schema_validator import validate_student_candidate, validate_public_question
from tests.test_native_public_renderer import question, source
from tests.test_native_fixed_option_labels import fixture, stem, png


class LowercaseOptionTests(unittest.TestCase):
    def test_composite_lowercase_keeps_exact_source_case_and_unchanged_uppercase(self):
        selectors=['q/option/a/0','q/option/b/0','q/option/c/0']
        self.assertEqual(selector_atoms(selectors),selectors)
        self.assertEqual(source_option_layout('a．旧甲  b．旧乙  c．旧丙',selectors),
                         [('a．','  '),('b．','  '),('c．','')])
        for mixed in (['q/option/a/0','q/option/B/0'],['q/option/A/0','q/option/b/0']):
            with self.assertRaises(ValueError):selector_atoms(mixed)
        for source_label,selector in [('a','A'),('A','a')]:
            with self.assertRaisesRegex(ValueError,'CASE_MISMATCH'):
                source_option_layout(source_label+'．旧文','q/option/'+selector+'/0')
        with self.assertRaises(ValueError):
            source_option_layout('a．旧甲  B．旧乙',['q/option/a/0','q/option/b/0'])

    def test_lowercase_text_options_render_without_uppercasing_or_source_prose(self):
        raw=source('旧题干','a．旧甲  b．旧乙  c．旧丙')
        bindings=[{'paragraph_id':'xml-p1','action':'replace','selectors':['q/prompt/0']},
                  {'paragraph_id':'xml-p2','action':'replace','selectors':[['q/option/'+l+'/0' for l in 'abc']]}]
        manifest=compile_native_manifest(raw,{},bindings)
        value=question();value.update(local_id='q',kind='multiple_choice',options=[
            {'id':l,'content':[{'type':'text','text':'新'+l}]} for l in 'abc'])
        validate_public_question(value)
        output=render_native_public(raw,{},manifest,[value])
        self.assertEqual(Document(BytesIO(output)).paragraphs[1].text,'a．新a  b．新b  c．新c')
        value['options'][0]['content'][0]['text']='A．wrong case body'
        with self.assertRaisesRegex(ValueError,'GENERATED_CASE_MISMATCH'):
            render_native_public(raw,{},manifest,[value])

    def test_lowercase_label_only_fresh_images_and_skeleton_match_exact_option_ids(self):
        raw,structure,row=fixture(prefixes=('a．','\u00a0b．','\u00a0c．'))
        structure['sections'][0]['questions'][0]['kind']='multiple_choice'
        row['images']={rid:'q/option/'+l+'/0' for rid,l in zip(row['images'],'abc')}
        manifest=compile_native_manifest(raw,structure,[row,stem()])
        self.assertEqual(manifest['entries'][0]['fixed_option_labels'],{'0':'a．','1':'\u00a0b．','2':'\u00a0c．'})
        value=question();value.update(local_id='q',kind='multiple_choice',options=[
            {'id':l,'content':[{'type':'asset','asset_id':'fresh'+l,'alt':'public'}]} for l in 'abc'])
        validate_public_question(value)
        output=render_native_public(raw,structure,manifest,[value],asset_resolver=lambda *_:png())
        self.assertEqual(Document(BytesIO(output)).paragraphs[0].text,'a．\u00a0b．\u00a0c．')
        bad={**row,'images':dict(row['images'])};first=next(iter(bad['images']))
        bad['images'][first]='q/option/A/0'
        with self.assertRaises(ValueError):compile_native_manifest(raw,structure,[bad,stem()])
        requirement={'component_path':'option/a/0','type':'text','source_container':'inline',
                     'capacity_policy':'preserve_container_no_truncation'}
        slot=author_slot({'native_content_requirements':[requirement]})
        fresh=question();fresh['options']=[{'id':'A','content':[{'type':'text','text':'old default'}]}]
        apply_shape(fresh,slot)
        self.assertEqual([o['id'] for o in fresh['options']],['a'])

    def test_three_native_contracts_and_provider_schema_keep_lowercase_homogeneous_options(self):
        import json
        from pathlib import Path
        import jsonschema
        from tools.deepseek_json_contract import output_schema
        def schemas(node):
            if isinstance(node,dict):
                if 'selectors' in node.get('properties',{}):yield node['properties']['selectors']['items']
                for value in node.values():yield from schemas(value)
            elif isinstance(node,list):
                for value in node:yield from schemas(value)
        root=Path(__file__).resolve().parents[1]
        contracts=[json.loads((root/'contracts'/f'{name}.schema.json').read_text()) for name in
                   ('native-template-bindings-v1','template-structure-v1','native-semantic-rebind-v1')]
        contracts.append(output_schema('template_structure_parser'))
        for contract in contracts:
            branches=list(schemas(contract));self.assertTrue(branches)
            for branch in branches:
                jsonschema.validate(['q/option/a/0','q/option/b/0'],branch)
                with self.assertRaises(jsonschema.ValidationError):
                    jsonschema.validate(['q/prompt/0','q/option/b/0'],branch)
