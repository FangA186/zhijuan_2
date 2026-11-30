"""Offline full service chain with only remote adapter and storage boundaries fake."""
from copy import deepcopy
from io import BytesIO
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

from docx import Document
from pypdf import PdfReader
from reference_code.adapter_contract import RunResult
from services.blueprint.template_slots import build_template_slots
from services.exam.generation_context import GenerationContext, GenerationFailure
from services.exam.student_generation import generate_student
from services.exam.template_structure import safe_template_structure
from services.workbench.generated_paper import render_generated_artifacts
from services.workbench.native_requirements import attach_native_requirements
from services.workbench.native_template_workflow import (compile_proposal, freeze_native,
    native_render_context)
from services.workbench.template_binding import project_structure
from tests.test_student_native_flow_fixture import fixture, public_response


class StudentNativeFlowTests(unittest.TestCase):
    def test_dynamic_word_full_student_chain_and_stale_replay(self):
        raw, structure, proposal, bundle = fixture()
        with tempfile.TemporaryDirectory() as directory:
            assets = Path(directory) / 'assets'
            with patch('services.workbench.native_template_workflow.TemplateFileStore.read', return_value=raw), patch(
                    'services.template_documents.repository.TemplateDocumentRepository.__init__', return_value=None), patch(
                    'services.template_documents.repository.TemplateDocumentRepository.get_source_bundle', return_value=bundle), patch(
                    'services.diagram_assets.ASSET_DIR', assets):
                record = compile_proposal(bundle, structure, proposal)
                session = {'session_id': 'session-offline-tiny', 'exam_id': 'exam-offline-tiny',
                    'state': {'structure': structure, 'native_template': record}}
                projected, issues = project_structure(structure)
                self.assertFalse([issue for issue in issues if issue['blocking']])
                normalized = safe_template_structure(projected)
                spec = {'generation_mode': 'student_only', 'title': '全新学生草稿',
                    'stage': 'primary', 'stage_year': 3, 'grade_label': '三年级', 'subject_label': '语文',
                    'subject_code': 'chinese', 'total_score_x100': 200, 'duration_minutes': 20,
                    'taught_scope': {'topics': [], 'excluded_topics': []},
                    'sections': [{'id': 's1', 'title': '阅读与拼音', 'question_type': 'material_group',
                        'count': 2, 'total_score_x100': 200}],
                    'confirmed_template': {'template_id': structure['template_id'], 'structure_version': 1}}
                with patch('services.workbench.repository.WorkbenchRepository') as repository:
                    repository.return_value.get.return_value = session
                    context = attach_native_requirements(spec, {'structure': normalized}, session['exam_id'])
                slots = build_template_slots(spec, context['structure'])
                self.assertEqual(len(slots), 1)
                slot = slots[0]
                slot.update(question_revision_id='offline-qrev-1', spec_revision=1, plan_revision=1)
                emitted, requests = [], []
                class Adapter:
                    def run_stage(self, request, emit, cancelled):
                        requests.append(request)
                        return RunResult('SUCCEEDED', public_response(request), ('offline-request',),
                            {'fixture': True, 'not_real_provider_usage': True}, None)
                ctx = GenerationContext(Adapter(), spec, slot, 'q01', session['exam_id'],
                    None, emitted.append, lambda: False)
                ctx.same_paper = []
                result = generate_student(ctx, ['原共享材料从旧河岸开始。'], [], None)
                self.assertEqual(result['validation']['overall_status'], 'REVIEW')
                self.assertEqual(result['validation']['answer_verification'], 'NOT_RUN')
                self.assertEqual([request.role for request in requests], ['student_author'])
                encoded = json.dumps(requests[0].input_payload, ensure_ascii=False)
                self.assertNotIn('原共享材料', encoded)
                self.assertNotIn('PRIVATE_ORIGINAL_ANSWER', encoded)
                self.assertEqual(set(result['candidate']), {'public'})
                with self.assertRaises(GenerationFailure):
                    ctx.run('solver', {}, 'blind_result')
                rows = [{'slot_id': slot['slot_id'], **result}]
                job = {'status': 'COMPLETED', 'generation_mode': 'student_only', 'slots': [
                    {**slot, 'status': 'REVIEW_REQUIRED'}], 'spec_snapshot': spec,
                    'plan_snapshot': {'slots': slots}, 'workbench_session_id': session['session_id'],
                    'reference_layout_snapshot': freeze_native(record, structure, bundle)}
                render_record, source = native_render_context(session, job, rows)
                # Real production converter, with its existing sandbox and no model network.
                artifacts, report = render_generated_artifacts(job, rows, render_record, structure, source)
                self.assertEqual([item[0] for item in artifacts], ['student', 'student'])
                self.assertEqual(report['status'], 'REVIEW')
                self.assertFalse(report['accepted'])
                docx, pdf = artifacts[0][3], artifacts[1][3]
                with ZipFile(BytesIO(docx)) as package:
                    xml = package.read('word/document.xml').decode()
                    self.assertNotIn('PRIVATE_ORIGINAL_ANSWER', xml)
                    self.assertNotIn('原共享材料', xml)
                    self.assertEqual(xml.count('全新共享材料'), 1)
                    self.assertEqual(len([name for name in package.namelist() if name.startswith('word/media/')]), 1)
                document = Document(BytesIO(docx))
                self.assertEqual(len(document.tables), 1)
                self.assertEqual(document.tables[0].cell(1, 0).text, '整理新书')
                self.assertEqual(document.sections[0]._sectPr.find(
                    '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}cols').get(
                    '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}num'), '2')
                pages = PdfReader(BytesIO(pdf)).pages
                self.assertGreater(len(pages), 0)
                text = ''.join(page.extract_text() for page in pages)
                self.assertIn('全新共享材料', text)
                self.assertIn('整理新书', text)
                self.assertNotIn('PRIVATE_ORIGINAL_ANSWER', text)
                changed = deepcopy(job)
                changed['reference_layout_snapshot']['semantic_digest'] = 'stale'
                with self.assertRaisesRegex(ValueError, 'SNAPSHOT_STALE'):
                    native_render_context(session, changed, rows)
                out = os.getenv('ZHIJUAN_NATIVE_FLOW_EVIDENCE_DIR')
                if out:
                    target = Path(out)
                    target.mkdir(parents=True, exist_ok=True)
                    (target / 'tiny-student.docx').write_bytes(docx)
                    (target / 'tiny-student.pdf').write_bytes(pdf)
                    (target / 'flow-result.json').write_text(json.dumps({
                        'fixture_only': True, 'real_model_calls': 0, 'remote_roles': [r.role for r in requests],
                        'real_docx_to_pdf': True, 'fit_report': report,
                        'source_sha256': proposal['source_sha256']}, ensure_ascii=False, indent=2))
