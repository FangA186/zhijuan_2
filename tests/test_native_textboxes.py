"""Textbox own-content closure, safe alternatives and private-source replacement."""
from io import BytesIO
from zipfile import ZipFile
import unittest
from lxml import etree as ET
from services.reference_layout.native_manifest import compile_native_manifest, native_source_inventory, source_tree
from services.reference_layout.native_model import NS, parts, text, q
from services.reference_layout.native_render import render_native_public
from services.reference_layout.native_textbox_policy import V, WP, O
from tests.native_textbox_fixtures import textbox_source, mutate
from tests.test_native_public_renderer import question


def bindings():
    return [{'paragraph_id': 'xml-p1', 'action': 'replace', 'selectors': ['context/title']},
            {'paragraph_id': 'xml-p2', 'action': 'replace', 'selectors': ['q1/prompt/0']},
            {'paragraph_id': 'xml-p3', 'action': 'replace', 'selectors': []}]


class NativeTextboxTests(unittest.TestCase):
    def test_inventory_counts_only_owned_text_and_marks_trusted_mirror(self):
        raw = textbox_source(); _, nodes = source_tree(raw)
        self.assertEqual(text(nodes['xml-p1']), 'OLD_OUTER')
        self.assertEqual(len(parts(nodes['xml-p1'])), 1)
        rows = native_source_inventory(raw)['paragraphs']
        self.assertEqual(rows[2]['mirror_of'], 'xml-p2')
        self.assertEqual(rows[2]['inline_text_parts'], 0)
        self.assertTrue(rows[0]['holds_textbox'])
        raw = textbox_source(holder_text='')
        self.assertEqual(native_source_inventory(raw)['paragraphs'][0]['inline_text_parts'], 0)

    def test_real_renderer_preserves_holder_and_both_geometries_but_only_new_public_text(self):
        raw = textbox_source(); before = bytes(raw)
        manifest = compile_native_manifest(raw, {}, bindings())
        output = render_native_public(raw, {}, manifest, [question()], public_context={'context/title': 'NEW_TITLE'})
        with ZipFile(BytesIO(output)) as archive: root = ET.fromstring(archive.read('word/document.xml'))
        words = root.xpath('//w:t/text()', namespaces=NS)
        self.assertEqual(words.count('新的公开题面'), 2)
        self.assertIn('NEW_TITLE', words)
        self.assertNotIn('OLD_PRIVATE_LABEL', ''.join(words)); self.assertNotIn('OLD_OUTER', ''.join(words))
        self.assertEqual(len(list(root.iter(q('p')))), 3)
        self.assertEqual(root.find('.//{'+V+'}shape').get('style'),
                         source_tree(raw)[0].find('.//{'+V+'}shape').get('style'))
        self.assertEqual(raw, before)
        self.assertEqual(manifest['entries'][2]['mirror_of'], 'xml-p2')

    def test_holder_delete_canonical_delete_independent_mirror_and_missing_inner_rejected(self):
        raw = textbox_source()
        for index, updates in [(0, {'action':'exclude','selectors':[]}), (0, {'action':'blank','selectors':[]}),
                               (1, {'action':'exclude','selectors':[]}), (2, {'selectors':['q1/prompt/1']})]:
            rows = bindings(); rows[index].update(updates)
            with self.assertRaises(ValueError): compile_native_manifest(raw, {}, rows)
        with self.assertRaisesRegex(ValueError, 'UNMAPPED'):
            compile_native_manifest(raw, {}, bindings()[:2])

    def test_changed_text_geometry_binary_cache_field_and_unsafe_pict_stay_rejected(self):
        mutations = [
            lambda r: r.findall('.//w:t', NS)[-1].__setattr__('text', 'DIFFERENT'),
            lambda r: r.find('.//{'+WP+'}extent').set('cx', '1270001'),
            lambda r: r.find('.//{'+V+'}shape').set('{'+O+'}gfxdata', 'UEsDBA=='),
            lambda r: ET.SubElement(r.find('.//w:txbxContent/w:p', NS), q('fldSimple')),
            lambda r: ET.SubElement(r.find('.//w:pict', NS), '{'+V+'}imagedata'),
            lambda r: r.find('.//{'+V+'}shape').set('style', 'position:absolute;background:url(file:///private)')]
        for change in mutations:
            with self.subTest(change=change), self.assertRaises(ValueError):
                compile_native_manifest(mutate(textbox_source(), change), {}, bindings())

    def test_single_static_vml_textbox_keeps_own_paragraph_bound(self):
        raw = textbox_source(paired=False)
        manifest = compile_native_manifest(raw, {}, bindings()[:2])
        self.assertNotIn('mirror_of', manifest['entries'][1])
        render_native_public(raw, {}, manifest, [question()], public_context={'context/title': 'NEW'})

    def test_mirror_preserves_generated_linebreaks_and_emphasis_without_reusing_original_text(self):
        raw = textbox_source(); manifest = compile_native_manifest(raw,{},bindings())
        value = question(); value['prompt'][0]['text'] = '新【公开】\n第二行'
        output = render_native_public(raw,{},manifest,[value],public_context={'context/title':'NEW'})
        _, ps = source_tree(output)
        for identifier in ('xml-p2','xml-p3'):
            self.assertEqual(len(ps[identifier].findall('.//w:br',NS)),1)
            self.assertEqual(len(ps[identifier].findall('.//w:em',NS)),1)
        self.assertEqual(text(ps['xml-p2']),text(ps['xml-p3']))

    def test_free_source_shape_identifier_is_system_renamed_without_source_mutation(self):
        raw = mutate(textbox_source(), lambda r: r.find('.//{'+V+'}shape').set('id','OLD_PRIVATE_METADATA'))
        manifest = compile_native_manifest(raw,{},bindings())
        before = bytes(raw)
        result = render_native_public(raw,{},manifest,[question()],public_context={'context/title':'NEW'})
        with ZipFile(BytesIO(result)) as package:
            self.assertFalse(any(b'OLD_PRIVATE_METADATA' in package.read(name) for name in package.namelist()))
        original = source_tree(raw)[0].find('.//{'+V+'}shape')
        rendered = source_tree(result)[0].find('.//{'+V+'}shape')
        self.assertEqual(original.get('id'),'OLD_PRIVATE_METADATA')
        self.assertEqual(rendered.get('id'),'student-textbox-1')
        self.assertEqual(rendered.get('type'),original.get('type'))
        self.assertEqual(rendered.get('style'),original.get('style'))
        self.assertEqual(raw,before)
        for field in ('title','alt'):
            with self.assertRaises(ValueError):
                compile_native_manifest(mutate(raw,lambda r: r.find('.//{'+V+'}shape').set(field,'PRIVATE')),{},bindings())
