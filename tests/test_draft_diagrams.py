"""Draft scientific figure contract, storage integrity, publication projection and Word."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile
from docx import Document
from fastapi import HTTPException
from services.draft_first.diagrams import prepare_drawings, assert_figure_references, save_drawings
from services.draft_first.diagram_projection import read_figure, figure_files
from services.draft_first.validation import validate_paper
from services.template_search.storage import TemplateFileStore
from services.draft_first.word_inplace import build_inplace_word
from tests.word_inplace_fixtures import content, source_docx, spec


def sample():
    paper=content()
    for n in paper['nodes']:
        n.setdefault('asset',None); n.setdefault('source_refs',[]); n.setdefault('number_label',None)
    paper['nodes'][-2]['text']='如图，圆心为O，AB为直径，说明图中点的关系。'
    drawing={'node_id':'q3_fig','parent_id':'q3','order':0,'spec':{
        'kind':'scientific','family':'graph','width':320,'height':320,'panel_count':1,
        'elements':[{'type':'ellipse','panel':0,'box':[60,60,260,260]},
                    {'type':'line','panel':0,'points':[[60,160],[260,160]]},
                    {'type':'text','panel':0,'x':145,'y':165,'text':'O','size':20},
                    {'type':'text','panel':0,'x':40,'y':155,'text':'A','size':20},
                    {'type':'text','panel':0,'x':270,'y':155,'text':'B','size':20}]}}
    return {'paper':paper,'scoring_intent':{'target_total_score_x100':None,'deferred_issues':[]},
            'diagrams':[drawing]}


class DiagramTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.store=TemplateFileStore(self.tmp.name)

    def prepare(self,payload=None):
        paper,files=prepare_drawings(payload or sample())
        paper=validate_paper(paper);assert_figure_references(paper)
        return paper,files

    def test_complete_contract_to_png_to_word(self):
        from services.draft_first.worker import _checked_payload
        result=_checked_payload({'job_kind':'draft_generation','input':{'spec':{}}},sample())
        paper,files=result['paper'],result['generated_images']
        registry=save_drawings('sid',files,self.store)
        image=next(n for n in paper['nodes'] if n['kind']=='image')
        raw=read_figure(paper,registry,image['asset']['asset_id'],self.store)
        self.assertTrue(raw.startswith(b'\x89PNG'))
        result=build_inplace_word(source_docx(),paper,spec(),None,registry,self.store)
        self.assertEqual(result['quality']['issues'],[])
        from services.draft_first.layout_word_only import _quality
        self.assertEqual(_quality(result['quality'])['expected_images'],1)
        with ZipFile(BytesIO(result['docx'])) as z:
            media=[n for n in z.namelist() if n.startswith('word/media/')]
            self.assertEqual(len(media),1);self.assertEqual(z.read(media[0]),raw)
        doc=Document(BytesIO(result['docx']))
        self.assertNotIn('公开图', ''.join(doc.element.xpath('//w:t/text()')))
        self.assertTrue(doc.element.xpath('//*[local-name()="docPr"]/@descr'))
        marks=doc.element.xpath('//w:bookmarkStart/@w:name')
        self.assertEqual(len(marks),len(paper['nodes']))
        self.assertNotIn('storage_key',figure_files('sid',registry)[0])
        self.assertEqual(save_drawings('sid',files,self.store),registry)

    def test_invalid_parent_order_and_duplicate_identity(self):
        for key,value in [('parent_id','missing'),('parent_id','sec_s1'),('node_id','q3'),('order',1)]:
            p=sample();p['diagrams'][0][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):self.prepare(p)

    def test_rejects_executable_external_and_out_of_canvas_specs(self):
        for extra in ({'url':'http://example.invalid/x'}, {'svg':'<script/>'}):
            p=sample();p['diagrams'][0]['spec'].update(extra)
            with self.assertRaises(ValueError):self.prepare(p)
        p=sample();p['diagrams'][0]['spec']['elements'][1]['points'][0][0]=9000
        with self.assertRaises(ValueError):self.prepare(p)

    def test_private_labels_fail_before_publication(self):
        p=sample();p['diagrams'][0]['spec']['elements'][-1]['text']='答案：A'
        with self.assertRaises(ValueError):self.prepare(p)

    def test_missing_referenced_figure_is_not_complete(self):
        p=sample();p['diagrams']=[]
        with self.assertRaisesRegex(ValueError,'缺少关联配图'):self.prepare(p)

    def test_foreign_missing_stale_and_corrupt_assets_rejected(self):
        paper,files=self.prepare();registry=save_drawings('sid',files,self.store)
        aid=files[0]['asset_id']
        with self.assertRaises(HTTPException):read_figure(paper,{},aid,self.store)
        old=deepcopy(paper);old['nodes']=[n for n in old['nodes'] if n['kind']!='image']
        with self.assertRaises(HTTPException):read_figure(old,registry,aid,self.store)
        self.store.root.joinpath(registry[aid]['storage_key']).write_bytes(b'corrupted')
        with self.assertRaises(HTTPException):read_figure(paper,registry,aid,self.store)

    def test_existing_text_only_outputs_remain_compatible(self):
        p=sample();p.pop('diagrams');p['paper']['nodes'][-2]['text']='求方程的解。'
        paper,files=self.prepare(p);self.assertEqual(files,[])

    def test_wire_schema_exposes_the_same_drawing_contract(self):
        import json
        from jsonschema import Draft202012Validator
        from services.draft_first.diagrams import drawing_schema
        schema=json.loads(Path('contracts/draft-generation-v1.schema.json').read_text())
        self.assertEqual(schema['properties']['diagrams'],drawing_schema())
        Draft202012Validator(schema).validate(sample())
