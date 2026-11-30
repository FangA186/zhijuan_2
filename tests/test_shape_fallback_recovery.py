from io import BytesIO
from unittest import TestCase
from zipfile import ZipFile

from docx import Document
from lxml import etree as ET

from services.reference_layout.native_model import NS
from services.workbench.native_parser_capability import source_native_capability
from services.workbench.structure_feedback import project_template_task
from services.workbench.vml_fallback import VML, OFFICE, MC, WPS


def shape_source(marker='', *, geometry='line', fallback='line', modern=True):
    data = BytesIO()
    Document().save(data)
    out = BytesIO()
    with ZipFile(data) as original, ZipFile(out, 'w') as result:
        for name in original.namelist():
            raw = original.read(name)
            if name == 'word/document.xml':
                root = ET.fromstring(raw)
                namespaces = {**NS, 'v': VML, 'o': OFFICE, 'mc': MC, 'wps': WPS}
                xmlns = ' '.join(f'xmlns:{k}="{v}"' for k, v in namespaces.items())
                shape = f'<v:{fallback}><v:imagedata o:title="" {marker}/></v:{fallback}>'
                content = f'<mc:AlternateContent><mc:Choice Requires="wps"><w:drawing><wps:wsp><a:prstGeom prst="{geometry}"/></wps:wsp></w:drawing></mc:Choice><mc:Fallback><w:pict>{shape}</w:pict></mc:Fallback></mc:AlternateContent>'
                para = ET.fromstring(f'<w:p {xmlns}><w:r>{content if modern else shape}</w:r></w:p>')
                root.find('w:body', NS).insert(0, para)
                raw = ET.tostring(root)
            result.writestr(name, raw)
    return out.getvalue()


class ShapeFallbackRecoveryTests(TestCase):
    def test_vector_line_marker_routes_to_review(self):
        cap = source_native_capability(shape_source())
        self.assertEqual(cap['mode'], 'STRUCTURE_ONLY')
        self.assertEqual(cap['legacy_image_anchors'], 0)
        self.assertFalse(cap['native_binding_supported'])

    def test_external_broken_or_ambiguous_object_stays_blocked(self):
        for options in ({'marker': 'r:id="missing"'}, {'marker': 'src="https://example.invalid/x"'},
                        {'marker':'r:link="external"'}, {'fallback':'image'},
                        {'geometry':'rect'}, {'modern':False}):
            with self.subTest(options=options), self.assertRaisesRegex(ValueError, 'UNTRUSTED_RELATION'):
                source_native_capability(shape_source(**options))

    def test_old_jobs_and_new_errors_receive_different_recovery(self):
        job = {'job_id':'j','job_kind':'template_parse','status':'FAILED','error':'NATIVE_CAPABILITY_UNTRUSTED_RELATION'}
        self.assertIn('原文件重试',project_template_task(job,'j')['failure']['action'])
        job['error'] += ':MISSING'
        self.assertEqual(project_template_task(job,'j')['failure']['recovery'],'replace_source')
        job['status']='RECONCILING'
        self.assertNotIn('recovery',project_template_task(job,'j')['failure'])

    def test_only_structure_only_requests_can_omit_null_binding(self):
        from types import SimpleNamespace
        import json
        from services.agent_runtime.validation.final_payload import decode_final_payload
        question = dict(id='q1', number_label='1', kind=None, score_x100=None,
                        source_pages=[1], material_group_id=None, response_format=None,
                        children=[], answer_space=dict(lines=None, height_mm=None))
        structure = dict(schema_version=1, template_id='t', version=1, material_groups=[], unresolved=[],
                         sections=[dict(id='s1', title='A', score_x100=None, instructions=None, questions=[question])],
                         header=dict(title='T', total_score_x100=None, duration_minutes=None, student_fields=[], source_region=None),
                         layout=dict(paper_size=None, columns=None, font_size_pt=None))
        ctx = dict(source_page_contract=dict(allowed_pages=[1]))
        req = SimpleNamespace(role='template_structure_parser', input_payload={'input':ctx})
        state = {'output':json.dumps(structure)}
        self.assertIsNotNone(decode_final_payload(req,state)[1])
        ctx.update(native_capability=dict(mode='STRUCTURE_ONLY', native_binding_supported=False),
                   native_structure_only={'native_binding_proposal':None})
        result, error = decode_final_payload(req,state)
        self.assertIsNone(error)
        self.assertIsNone(result['native_binding_proposal'])
        for invalid in [dict(structure, native_binding_proposal={'untrusted':True}),
                        dict(structure, template_id='wrong'),dict(structure, sections=[])]:
            ctx['template_id']='t'
            self.assertIsNotNone(decode_final_payload(req,{'output':json.dumps(invalid)})[1])
