"""Repeated source relationships must become independent, trusted public figures."""
from io import BytesIO
from zipfile import ZipFile
import hashlib
import unittest
from docx import Document
from lxml import etree as ET
from PIL import Image
from services.reference_layout.native_manifest import compile_native_manifest
from services.reference_layout.native_model import NS
from services.reference_layout.native_render import render_native_public
from tests.test_native_public_renderer import question
from tests.native_textbox_fixtures import mutate


def png(color):
    stream = BytesIO(); Image.new('RGB', (12, 12), color).save(stream, format='PNG')
    return stream.getvalue()


def repeated_source():
    document = Document()
    for _ in range(2): document.add_paragraph().add_run().add_picture(BytesIO(png('red')))
    stream = BytesIO(); document.save(stream)
    return stream.getvalue()


def image_bindings(raw, selectors):
    with ZipFile(BytesIO(raw)) as package: root = ET.fromstring(package.read('word/document.xml'))
    rid = root.xpath('//a:blip/@r:embed', namespaces=NS)[0]
    return [{'paragraph_id': f'xml-p{i}', 'action': 'replace', 'selectors': [None,None],
             'images': {rid: selector}} for i, selector in enumerate(selectors,1)]


class NativeImageOccurrenceTests(unittest.TestCase):
    def test_same_source_rid_two_public_pngs_no_old_asset_and_immutable_source(self):
        raw = repeated_source(); before = bytes(raw)
        rows = image_bindings(raw, ['q1/prompt/0','q1/prompt/1'])
        value = question(); value['prompt'] = [{'type':'asset','asset_id':'new1','alt':'one'},
                                              {'type':'asset','asset_id':'new2','alt':'two'}]
        manifest = compile_native_manifest(raw, {}, rows)
        output = render_native_public(raw, {}, manifest, [value],
                                      asset_resolver=lambda aid, _: png('blue' if aid=='new1' else 'green'))
        with ZipFile(BytesIO(output)) as package:
            root = ET.fromstring(package.read('word/document.xml'))
            ids = root.xpath('//a:blip/@r:embed', namespaces=NS)
            self.assertEqual(len(set(ids)), 2)
            pictures = [package.read(n) for n in package.namelist() if n.startswith('word/media/')]
            self.assertEqual(set(pictures), {png('blue'),png('green')})
            self.assertNotIn(png('red'), pictures)
            self.assertNotIn('word/embeddings/', '\n'.join(package.namelist()))
        self.assertEqual(raw, before)
        self.assertEqual(rows[0]['images'].keys(), rows[1]['images'].keys())

    def test_clone_never_accepts_external_or_escaped_relationships(self):
        raw = repeated_source()
        rows = image_bindings(raw,['q1/prompt/0','q1/prompt/1'])
        value = question(); value['prompt'] = [{'type':'asset','asset_id':str(i),'alt':'public'} for i in range(2)]
        with ZipFile(BytesIO(raw)) as package: entries = {n:package.read(n) for n in package.namelist()}
        rid = next(iter(rows[0]['images']))
        for change in ({'TargetMode':'External','Target':'https://invalid'}, {'Target':'../../private'}):
            rels = ET.fromstring(entries['word/_rels/document.xml.rels'])
            next(n for n in rels if n.get('Id')==rid).attrib.update(change)
            output = BytesIO()
            with ZipFile(output,'w') as package:
                for n,data in entries.items():
                    package.writestr(n, ET.tostring(rels) if n.endswith('document.xml.rels') else data)
            source = output.getvalue(); manifest = compile_native_manifest(source,{},rows)
            with self.assertRaises(ValueError):
                render_native_public(source,{},manifest,[value],asset_resolver=lambda *_:png('blue'))

    def test_fixed_system_asset_requires_consumption_and_disallows_context_override(self):
        raw = repeated_source()
        rows = image_bindings(raw,['context/student_fields','q1/prompt/0'])
        value = question(); value['prompt'] = [{'type':'asset','asset_id':'q','alt':'public'}]
        manifest = compile_native_manifest(raw,{},rows)
        render_native_public(raw,{},manifest,[value],asset_resolver=lambda *_:png('blue'),
                             public_assets={'context/student_fields':{'asset_id':'fields','alt':'public system fields'}})
        for assets in ({'context/other':{'asset_id':'x','alt':'a'}},
                       {'context/student_fields':{'asset_id':'x','alt':'a','bytes':b'private'}}):
            with self.assertRaises(ValueError):
                render_native_public(raw,{},manifest,[value],public_assets=assets)
        with self.assertRaises(ValueError):
            render_native_public(raw,{},manifest,[value],public_context={'context/student_fields':'overwrite'},
                public_assets={'context/student_fields':{'asset_id':'x','alt':'a'}})

    def test_unconsumed_system_image_and_same_paragraph_repeated_rid_fail_closed(self):
        from tests.test_native_public_renderer import source
        raw = source('old'); manifest = compile_native_manifest(raw,{},[
            {'paragraph_id':'xml-p1','action':'replace','selectors':['q1/prompt/0']}])
        with self.assertRaisesRegex(ValueError,'UNMAPPED'):
            render_native_public(raw,{},manifest,[question()],public_assets={
                'context/student_fields':{'asset_id':'fields','alt':'public'}})

        doc = Document(); para = doc.add_paragraph()
        for _ in range(2): para.add_run().add_picture(BytesIO(png('red')))
        data = BytesIO(); doc.save(data); raw = data.getvalue()
        rows = image_bindings(raw,['q1/prompt/0']); rows[0]['selectors'] = [None,None,None]
        value = question(); value['prompt'] = [{'type':'asset','asset_id':'a','alt':'public'}]
        manifest = compile_native_manifest(raw,{},rows)
        with self.assertRaisesRegex(ValueError,'OCCURRENCE_AMBIGUOUS'):
            render_native_public(raw,{},manifest,[value],asset_resolver=lambda *_:png('blue'))

    def test_independent_fresh_pngs_clear_each_old_crop_but_preserve_source_frames(self):
        from services.reference_layout.native_model import q
        def add_crops(root):
            for blip, crop in zip(root.xpath('//a:blip',namespaces=NS),[{'r':'41570'},{'l':'59755','r':'-426'}]):
                ET.SubElement(blip.getparent(),'{'+NS['a']+'}srcRect',crop)
        raw=mutate(repeated_source(),add_crops);before=bytes(raw)
        rows=image_bindings(raw,['q1/prompt/0','q1/prompt/1'])
        value=question();value['prompt']=[{'type':'asset','asset_id':str(i),'alt':'public'} for i in range(2)]
        manifest=compile_native_manifest(raw,{},rows)
        result=render_native_public(raw,{},manifest,[value],asset_resolver=lambda aid,_:png('blue' if aid=='0' else 'green'))
        from services.reference_layout.native_manifest import source_tree
        original=source_tree(raw)[0];new=source_tree(result)[0]
        self.assertEqual([dict(n.attrib) for n in original.xpath('//*[local-name()="extent"]')],
                         [dict(n.attrib) for n in new.xpath('//*[local-name()="extent"]')])
        self.assertEqual([dict(n.attrib) for n in original.xpath('//a:srcRect',namespaces=NS)],
                         [{'r':'41570'},{'l':'59755','r':'-426'}])
        self.assertEqual([dict(n.attrib) for n in new.xpath('//a:srcRect',namespaces=NS)],
                         [{'r':'0','l':'0','t':'0','b':'0'},{'l':'0','r':'0','t':'0','b':'0'}])
        self.assertEqual(raw,before)
        bad=mutate(raw,lambda r:ET.SubElement(r.xpath('//a:blip',namespaces=NS)[0].getparent(),'{'+NS['a']+'}srcRect'))
        with self.assertRaisesRegex(ValueError,'CROP_AMBIGUOUS'):
            render_native_public(bad,{},compile_native_manifest(bad,{},rows),[value],asset_resolver=lambda *_:png('blue'))
