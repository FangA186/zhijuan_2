"""Real compiler regression for source-proven replace stems with missing images."""
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import unittest
from unittest.mock import Mock, patch

from docx import Document
from PIL import Image
from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_model import NS
from services.workbench.structure_repair import repair_plan, validate_repair
from tests.test_native_proposal_strict_schema import structure_payload


class MissingImageRepairTests(unittest.TestCase):
    def test_missing_images_only_admits_scoped_repair_and_preserves_source(self):
        picture = BytesIO()
        Image.new('RGB', (10, 10), 'white').save(picture, format='PNG'); picture.seek(0)
        doc = Document(); doc.add_paragraph('1. Synthetic prompt')
        mixed = doc.add_paragraph('Synthetic stem'); mixed.add_run().add_picture(picture)
        doc.add_paragraph('2. Next question')
        output = BytesIO(); doc.save(output); source = output.getvalue()
        _, paragraphs = source_tree(source)
        rid = paragraphs['xml-p2'].xpath('.//a:blip/@r:embed', namespaces=NS)[0]
        proposal = {'schema_version': 1, 'source_sha256': sha256(source).hexdigest(),
            'student_section_id': None, 'asset_semantics': [], 'bindings': [
                {'paragraph_id': 'xml-p1', 'action': 'replace', 'selectors': ['q1/prompt/0'], 'images': []},
                {'paragraph_id': 'xml-p2', 'action': 'replace', 'selectors': ['q1/prompt/1', None], 'images': []},
                {'paragraph_id': 'xml-p3', 'action': 'replace', 'selectors': ['q2/prompt/0'], 'images': []}]}
        original = structure_payload(proposal)
        question = original['sections'][0]['questions'][0]
        question.update(kind='pinyin_word_writing', score_x100=50)
        second = deepcopy(question); second.update(id='q2', number_label='2', kind='short_answer')
        original['sections'][0]['questions'].append(second)
        bundle = {'assets': [{'role': 'original', 'filename': 'synthetic.docx',
            'storage_key': 'private', 'sha256': sha256(source).hexdigest()}]}
        with patch('services.workbench.native_template_workflow.TemplateFileStore',
                return_value=Mock(read=Mock(return_value=source))):
            plan = repair_plan(original, bundle)
            self.assertEqual(plan['missing_owners'], [])
            self.assertEqual(set(plan['image_stem_repairs']), {'xml-p2'})
            repaired = deepcopy(original)
            new = repaired['native_binding_proposal']
            new['bindings'][1]['images'] = [{'relationship_id': rid, 'selector': 'q1/prompt/2'}]
            new['asset_semantics'] = [{'selector': 'q1/prompt/2', 'diagram_kind': 'pinyin',
                'diagram_shape': {'syllable_count': 2, 'blank_count': 2}}]
            result = validate_repair(original, repaired, plan, bundle)
            self.assertEqual(result['system_validation']['status'], 'DRAFT_ONLY_READY')
            self.assertFalse(result['system_validation']['publication_approved'])
            self.assertEqual(original['native_binding_proposal'], proposal)
            bad = deepcopy(repaired); bad['native_binding_proposal']['bindings'][2]['selectors'] = ['q1/prompt/3']
            with self.assertRaises(ValueError): validate_repair(original, bad, plan, bundle)
