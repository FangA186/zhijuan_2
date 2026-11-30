"""Source-only option prefixes are metadata, not author text or arbitrary retention."""
from copy import deepcopy
from io import BytesIO
from zipfile import ZipFile
import unittest
from docx import Document
from PIL import Image
from lxml import etree as ET
from services.reference_layout.native_manifest import compile_native_manifest, native_source_inventory, validate_manifest, source_tree
from services.reference_layout.native_model import NS
from services.reference_layout.native_render import render_native_public
from services.reference_layout.native_textboxes import strip_auto_binding_metadata
from tests.test_native_public_renderer import question


def png():
    f=BytesIO();Image.new('RGB',(12,12),'blue').save(f,format='PNG');return f.getvalue()


def fixture(prefixes=('A．','B．','C．','D．')):
    doc=Document();p=doc.add_paragraph()
    for prefix in prefixes:
        p.add_run(prefix);p.add_run().add_picture(BytesIO(png()))
    doc.add_paragraph('OLD_STEM')
    out=BytesIO();doc.save(out);raw=out.getvalue()
    # python-docx reuses the same rid: assign distinct internal source relationships.
    with ZipFile(BytesIO(raw)) as z:files={n:z.read(n) for n in z.namelist()}
    root=ET.fromstring(files['word/document.xml']);rels=ET.fromstring(files['word/_rels/document.xml.rels'])
    old=root.xpath('//a:blip/@r:embed',namespaces=NS)[0]
    template=next(n for n in rels if n.get('Id')==old)
    rids=[]
    for i,node in enumerate(root.xpath('//a:blip',namespaces=NS)):
        rid=f'rIdTest{i}';new=deepcopy(template);new.set('Id',rid);rels.append(new)
        node.set('{'+NS['r']+'}embed',rid);rids.append(rid)
    files['word/document.xml']=ET.tostring(root);files['word/_rels/document.xml.rels']=ET.tostring(rels)
    output=BytesIO()
    with ZipFile(output,'w') as z:
        for n,data in files.items():z.writestr(n,data)
    structure={'sections':[{'questions':[{'id':'q','kind':'single_choice'},{'id':'other','kind':'single_choice'}]}]}
    row={'paragraph_id':'xml-p1','action':'replace','selectors':[None]*(len(prefixes)+1),
         'images':{rid:f'q/option/{letter}/0' for rid,letter in zip(rids,'ABCD')}}
    return output.getvalue(),structure,row


def stem():
    return {'paragraph_id':'xml-p2','action':'replace','selectors':['q/prompt/0']}


class NativeFixedOptionTests(unittest.TestCase):
    def test_four_source_labels_are_retained_without_public_text_atoms_or_old_images(self):
        raw,structure,row=fixture();before=bytes(raw)
        inventory=native_source_inventory(raw)['paragraphs'][0]
        self.assertEqual(len(inventory['source_fixed_option_labels']),4)
        manifest=compile_native_manifest(raw,structure,[row,stem()])
        self.assertEqual(manifest['entries'][0]['fixed_option_labels'],{str(i):l+'．' for i,l in enumerate('ABCD')})
        self.assertNotIn('fixed_option_labels',strip_auto_binding_metadata(manifest['entries'][0]))
        value=question();value.update(local_id='q',kind='single_choice',
            options=[{'id':letter,'content':[{'type':'asset','asset_id':'fresh'+letter,'alt':'public'}]} for letter in 'ABCD'])
        rendered=render_native_public(raw,structure,manifest,[value],asset_resolver=lambda *_:png())
        self.assertEqual(Document(BytesIO(rendered)).paragraphs[0].text,'A．B．C．D．')
        self.assertEqual(len(source_tree(rendered)[0].xpath('//a:blip',namespaces=NS)),4)
        self.assertEqual(raw,before)
        self.assertNotIn('fixed_option_labels',row)

    def test_wrong_letter_owner_prompt_or_nonchoice_cannot_claim_fixed_metadata(self):
        raw,structure,row=fixture()
        first=next(iter(row['images']))
        for selector in ('q/option/B/0','q/prompt/0','other/option/A/0','q/option/AB/0'):
            wrong=deepcopy(row);wrong['images'][first]=selector
            with self.subTest(selector=selector),self.assertRaises(ValueError):compile_native_manifest(raw,structure,[wrong,stem()])
        bad=deepcopy(structure);bad['sections'][0]['questions'][0]['kind']='short_answer'
        with self.assertRaises(ValueError):compile_native_manifest(raw,bad,[row,stem()])

    def test_source_body_is_never_retained_and_model_metadata_is_not_authority(self):
        raw,structure,row=fixture(prefixes=('A．OLD_PRIVATE','B．'))
        row['fixed_option_labels']={'0':'A．OLD_PRIVATE'}
        manifest=compile_native_manifest(raw,structure,[row,stem()])
        self.assertNotIn('0',manifest['entries'][0].get('fixed_option_labels',{}))
        value=question();value.update(local_id='q',kind='single_choice',options=[{'id':letter,'content':[{'type':'asset','asset_id':letter,'alt':'public'}]} for letter in 'AB'])
        output=render_native_public(raw,structure,manifest,[value],asset_resolver=lambda *_:png())
        self.assertNotIn('OLD_PRIVATE',Document(BytesIO(output)).paragraphs[0].text)
        broken=deepcopy(manifest);broken['entries'][0]['fixed_option_labels']={'0':'A．OLD_PRIVATE'}
        from services.reference_layout.native_manifest import digest
        broken['manifest_digest']=digest({k:v for k,v in broken.items() if k!='manifest_digest'})
        with self.assertRaises(ValueError):validate_manifest(raw,structure,broken)

    def test_nonnull_label_text_atom_and_nonadjacent_image_cannot_fake_fixed_source_layout(self):
        raw,structure,row=fixture()
        row['selectors'][0]='q/option/A/1'
        with self.assertRaisesRegex(ValueError,'REQUIRES_NULL'):
            compile_native_manifest(raw,structure,[row,stem()])
        raw,structure,row=fixture()
        from tests.native_textbox_fixtures import mutate
        def separate(root):
            p=root.find('w:body/w:p',NS)
            run=ET.Element('{'+NS['w']+'}r');ET.SubElement(run,'{'+NS['w']+'}tab')
            p.insert(1,run)
        raw=mutate(raw,separate);row['selectors']=[None]*6
        with self.assertRaisesRegex(ValueError,'NOT_ADJACENT'):
            compile_native_manifest(raw,structure,[row,stem()])
