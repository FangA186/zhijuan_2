"""Explicit trusted full-source section retention never relaxes content closure."""
import copy
from io import BytesIO
from zipfile import ZipFile
import unittest
from lxml import etree as ET
from services.reference_layout.native_manifest import compile_native_manifest, validate_manifest, source_tree, digest
from services.reference_layout.native_model import NS, q
from services.reference_layout.native_render import render_native_public
from tests.test_native_public_renderer import source, question
from tests.native_textbox_fixtures import mutate


def multiple_sections():
    def change(root):
        section = root.find('w:body/w:sectPr', NS)
        for index,p in enumerate(root.findall('w:body/w:p',NS)):
            properties = ET.Element(q('pPr')); p.insert(0,properties)
            geo = copy.deepcopy(section)
            ET.SubElement(geo,q('cols'),{q('num'):str(index+1)})
            properties.append(geo)
    return mutate(source('OLD_PRIVATE_ONE','OLD_PRIVATE_TWO'),change)


def rows():
    return [{'paragraph_id':f'xml-p{i}','action':'replace','selectors':[f'q1/prompt/{i-1}']}
            for i in (1,2)]


class NativeSectionPolicyTests(unittest.TestCase):
    def test_default_refuses_multi_section_but_trusted_policy_preserves_all_geometry(self):
        raw = multiple_sections()
        with self.assertRaisesRegex(ValueError,'SECTION_ANCHOR_REQUIRED'):
            compile_native_manifest(raw,{},rows())
        manifest = compile_native_manifest(raw,{},rows(),preserve_all_sections=True)
        self.assertEqual(manifest['section_policy'],'PRESERVE_ALL_SOURCE_SECTIONS')
        validate_manifest(raw,{},manifest)
        value = question(); value['prompt'] = [{'type':'text','text':'NEW_ONE'},{'type':'text','text':'NEW_TWO'}]
        output = render_native_public(raw,{},manifest,[value])
        original = source_tree(raw)[0]; rendered = source_tree(output)[0]
        def geometries(root):
            return [[(item.tag, sorted((k,v) for k,v in item.attrib.items()
                         if not ET.QName(k).localname.startswith('rsid'))) for item in node.iter()]
                    for node in root.iter(q('sectPr'))]
        self.assertEqual(geometries(original),geometries(rendered))
        self.assertEqual(len(geometries(rendered)),3)
        xml = ET.tostring(rendered).decode()
        self.assertNotIn('OLD_PRIVATE',xml)
        self.assertIn('NEW_ONE',xml); self.assertIn('NEW_TWO',xml)

    def test_exclude_boundary_selected_section_or_nonbool_policy_cannot_opt_in(self):
        raw = multiple_sections()
        for entries,kwargs in [([rows()[0],{'paragraph_id':'xml-p2','action':'exclude'}],{'preserve_all_sections':True}),
                (rows(),{'preserve_all_sections':True,'student_section_id':'xml-p1'}),
                (rows(),{'preserve_all_sections':'true'}),(rows(),{'preserve_all_sections':1})]:
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):
                compile_native_manifest(raw,{},entries,**kwargs)

    def test_opt_in_still_rejects_missing_source_public_atoms_and_unknown_policy(self):
        raw=multiple_sections()
        with self.assertRaisesRegex(ValueError,'UNMAPPED'):
            compile_native_manifest(raw,{},rows()[:1],preserve_all_sections=True)
        manifest=compile_native_manifest(raw,{},rows(),preserve_all_sections=True)
        with self.assertRaises(ValueError): render_native_public(raw,{},manifest,[question()])
        manifest['section_policy']='MODEL_ASSERTED_LOCKED'
        manifest['manifest_digest']=digest({k:v for k,v in manifest.items() if k!='manifest_digest'})
        with self.assertRaisesRegex(ValueError,'SECTION_POLICY_INVALID'): validate_manifest(raw,{},manifest)

    def test_old_single_section_manifest_stays_unchanged(self):
        manifest=compile_native_manifest(source('old'),{},rows()[:1])
        self.assertNotIn('section_policy',manifest)
