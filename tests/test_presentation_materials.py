"""Bounded local upload, content extraction, explicit file roles and immutable staging."""
import hashlib
import json
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from docx import Document
from fastapi.testclient import TestClient
from services.api.main import app
from services.presentations import materials
from services.presentations.artifact import read_export


class MaterialTests(TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.object(materials,'STORE',self.tmp/'store'))
        self.enterContext(patch('services.public_errors.fastapi.explain',side_effect=AssertionError('model called')))
        self.client = TestClient(app)

    def upload(self, name, data):
        return self.client.post('/v1/presentations/materials',params={'filename':name},content=data,
                                headers={'Content-Type':'application/octet-stream'})

    def test_docx_table_text_gbk_txt_and_stage(self):
        doc = Document()
        doc.add_paragraph('命题要求')
        doc.add_table(rows=1,cols=1).cell(0,0).text='三道判断题'
        buf=BytesIO();doc.save(buf)
        word=self.upload('出题要求.docx',buf.getvalue())
        txt=self.upload('课文.txt','月相变化'.encode('gb18030'))
        self.assertEqual(self.upload('旧后缀.doc',buf.getvalue()).json()['format'],'docx')
        self.assertEqual(word.status_code,201,word.text)
        self.assertEqual(txt.status_code,201,txt.text)
        refs=[{'id':word.json()['id'],'role':'requirements'},{'id':txt.json()['id'],'role':'reference'}]
        out=self.tmp/'materials';out.mkdir()
        self.assertIsNone(materials.stage({'materials':refs},out))
        manifest=json.loads((out/'attachments.json').read_text())
        self.assertEqual([m['role'] for m in manifest],['requirements','reference'])
        self.assertIn('三道判断题',(self.tmp/manifest[0]['extracted_text']).read_text())
        self.assertIn('月相变化',(self.tmp/manifest[1]['extracted_text']).read_text())
        (materials.STORE/word.json()['id']/'content.txt').write_text('changed')
        with self.assertRaisesRegex(ValueError,'MATERIAL_CHANGED'):
            materials.stage({'materials':refs},out)

    def test_pptx_template_identity(self):
        data=(Path(__file__).resolve().parents[1]/'acceptance-runs/ppt-master-backend-20261123/离线联调样稿.pptx').read_bytes()
        res=self.upload('版式.pptx',data)
        self.assertEqual(res.status_code,201,res.text)
        meta=res.json()
        self.assertEqual(meta['slides'],2)
        self.assertIn('月相变化',(materials.STORE/meta['id']/'content.txt').read_text())
        out=self.tmp/'materials';out.mkdir()
        digest=materials.stage({'materials':[{'id':meta['id'],'role':'template'}]},out)
        self.assertEqual(digest,hashlib.sha256(data).hexdigest())
        self.assertEqual((out/'file-01.pptx').read_bytes(),data)

    def test_invalid_uploads_and_roles(self):
        for name,data in [('bad.exe',b'ab'),('../x.txt',b'x'),('bad.pdf',b'bad'),('bad.docx',b'bad'),('x.txt',b'\0bin')]:
            self.assertEqual(self.upload(name,data).status_code,422)
        ident=self.upload('x.txt',b'text').json()['id']
        for refs in ([{'id':ident,'role':'template'}], [{'id':ident,'role':'reference'}]*2,
                     [{'id':'../../any','role':'requirements'}]):
            with self.assertRaises(ValueError):
                materials.resolve(refs)
        z=BytesIO()
        with ZipFile(z,'w') as archive: archive.writestr('../x','bad')
        self.assertEqual(self.upload('x.pptx',z.getvalue()).status_code,422)
        remote=TestClient(app,client=('192.0.2.1',123))
        self.assertEqual(remote.post('/v1/presentations/materials?filename=test.txt').status_code,403)

    def test_rejects_over_limit_before_persisting(self):
        with patch('services.api.routes.presentation_material_routes.MAX_FILE_BYTES',3):
            self.assertEqual(self.upload('x.txt',b'1234').status_code,413)
        self.assertFalse(materials.STORE.exists())

    def test_template_mode_rejects_quick_export_receipt(self):
        root=self.tmp/'workspace';validation=root/'deck/validation';validation.mkdir(parents=True)
        (root/'result.pptx').write_bytes(b'file')
        receipt={'schema':'ppt-master.pptx-postflight-report.v1','status':'passed','package':{'slides':2},
                 'quality':{'source_match':'passed'},'export_policy':{'project_svg_contract':'strict'},
                 'output':{'bytes':4}}
        (validation/'result.report.json').write_text(json.dumps(receipt))
        with self.assertRaisesRegex(ValueError,'PRESENTATION_TEMPLATE_MISMATCH'):
            read_export(root,2,template_hash='0'*64)
