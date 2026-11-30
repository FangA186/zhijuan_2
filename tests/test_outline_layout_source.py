from unittest import TestCase
from services.draft_first.layout_source import layout_structure, validate_layout_source
from services.workbench.repository import WorkbenchConflict


class OutlineLayoutSourceTests(TestCase):
    def setUp(self):
        self.state = {'mineru_outline': {'template_id':'template','source_revision':'rev','headings':['听力']}}
        self.spec = {'content_outline': {'reference_template_id':'template','reference_content_mode':'layout_only'}}

    def test_outline_resolves_original_and_keeps_source_version(self):
        result = layout_structure(self.state,self.spec)
        self.assertEqual(result['template_id'],'template')
        self.assertEqual(result['source_revision'],'rev')
        validate_layout_source(result,self.spec,{'source_revision':'rev'})

    def test_changed_template_or_mode_cannot_select_another_file(self):
        self.spec['content_outline']['reference_template_id']='other'
        with self.assertRaises(ValueError): layout_structure(self.state,self.spec)
        self.spec['content_outline']['reference_template_id']='template'
        self.spec['content_outline']['reference_content_mode']='questions'
        with self.assertRaises(ValueError): layout_structure(self.state,self.spec)

    def test_changed_revision_or_frozen_hash_rejected(self):
        result=layout_structure(self.state,self.spec)
        with self.assertRaises(WorkbenchConflict):
            validate_layout_source(result,self.spec,{'source_revision':'other'})
        self.spec['layout_preferences']={'layout_profile':{'source':{'original_sha256':'old'}}}
        with self.assertRaises(WorkbenchConflict):
            validate_layout_source(result,self.spec,{'source_revision':'rev','original_sha256':'new'})

    def test_existing_structure_is_preserved_and_copy_is_independent(self):
        self.state['structure']={'template_id':'template','header':{'title':'原题头'}}
        result=layout_structure(self.state,self.spec)
        self.assertEqual(result,self.state['structure'])
        result['header']['title']='mutated'
        self.assertEqual(self.state['structure']['header']['title'],'原题头')

    def test_empty_vml_marker_is_not_an_image_but_real_reference_remains(self):
        from tests.test_shape_fallback_recovery import shape_source
        from services.draft_first.template_inventory import template_inventory
        self.assertEqual(sum(b['image_count'] for b in template_inventory(shape_source())['blocks']),0)
        self.assertEqual(sum(b['image_count'] for b in template_inventory(shape_source(
            'r:id="rIdMissing"'))['blocks']),1)
