"""Tests for DSH image capability patch, .doc conversion cache, and B-plan partial in-place Word."""
from io import BytesIO
import os
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from docx import Document
from docx.shared import Inches
from lxml import etree as ET
from PIL import Image

from services.agent_runtime.dsh.tool_policy import prepare_tool_policy, write_model_capability_patch
from services.draft_first.legacy_doc_source import (
    DOCX_MEDIA, convert_legacy_doc_bytes, convert_uploaded_template_doc, read_legacy_reference_docx,
)
from services.draft_first.word_integrity import assert_ooxml_tree_integrity
from services.draft_first.word_inplace.preview_v2 import preview_inplace_word


def _node(node_id, kind, parent_id, order, text, label=None):
    return {'node_id': node_id, 'kind': kind, 'parent_id': parent_id, 'order': order,
            'number_label': label, 'text': text, 'asset': None, 'source_refs': []}


def _chinese_multi_section_docx(with_tail_image=True):
    doc = Document()
    doc.add_paragraph('四年级语文')
    doc.add_paragraph('阶段性练习')
    doc.add_paragraph('时量：90分钟    分值：100分    计分：________')
    doc.add_paragraph('第1部分 积累与运用(70分)')
    doc.add_paragraph('一、旧题一(10分)')
    doc.add_paragraph('旧看拼音写词语内容')
    doc.add_paragraph('二、旧题二(15分)')
    doc.add_paragraph('旧基础运用内容')
    doc.add_paragraph('三、保留旧题三(15分)')
    doc.add_paragraph('原卷第三大题正文保持不变')
    doc.add_paragraph('第2部分 表达与交流(30分)')
    doc.add_paragraph('四、看图写话(30分)')
    doc.add_paragraph('原卷第四大题看图写话要求保持不变')
    if with_tail_image:
        img_buf = BytesIO()
        Image.new('RGB', (32, 24), (40, 120, 200)).save(img_buf, format='PNG')
        img_buf.seek(0)
        doc.add_picture(img_buf, width=Inches(1.0))
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _spec(title='四年级上册语文第一、二单元练习卷'):
    return {'title': title, 'duration_minutes': 100, 'curriculum_selection': {'textbooks': [{'dims': {
        'zxxnj': {'name': '四年级'}, 'zxxxk': {'name': '语文'}}}]}}


class DocPartialInplaceAndDshVisionTests(TestCase):
    def test_dsh_tool_policy_declares_image_modality_for_custom_model(self):
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as ws, \
             tempfile.TemporaryDirectory() as d2:
            policy = prepare_tool_policy(d1, 'error_explainer', ws, model_id='gpt-6-astra:balanced')
            text = Path(policy.patch_path).read_text(encoding='utf-8')
            self.assertIn('id: llm-deepseek', text)
            self.assertIn('gpt-6-astra:balanced', text)
            self.assertIn('"image"', text)
            p2 = write_model_capability_patch(d2, 'gpt-6-astra:balanced')
            self.assertIsNotNone(p2)
            self.assertIn('gpt-6-astra:balanced', Path(p2).read_text(encoding='utf-8'))
            with patch.dict(os.environ, {'ZHIJUAN_MODEL_SUPPORTS_IMAGE': '0'}):
                self.assertIsNone(write_model_capability_patch(Path(d2) / 'off', 'gpt-6-astra:balanced'))

    def test_legacy_doc_conversion_uses_sha256_cache_and_preserves_original_ref(self):
        fake_docx = _chinese_multi_section_docx(with_tail_image=False)
        calls = {'n': 0}

        def fake_convert(raw, *, extension='.doc'):
            calls['n'] += 1
            return fake_docx

        with tempfile.TemporaryDirectory() as cache_dir, \
             patch.dict(os.environ, {'ZHIJUAN_DOC_CACHE_DIR': cache_dir}), \
             patch('services.draft_first.legacy_doc_source.legacy_to_docx', side_effect=fake_convert):
            out1, _ = convert_legacy_doc_bytes(b'old-binary-doc', filename='t.doc', media_type='application/msword')
            out2, _ = convert_legacy_doc_bytes(b'old-binary-doc', filename='t.doc', media_type='application/msword')
            self.assertEqual(out1, fake_docx)
            self.assertEqual(out2, fake_docx)
            self.assertEqual(calls['n'], 1)

            saved_files = {}

            class _Store:
                def save(self, tid, name, raw):
                    key = f'{tid}/{name}'
                    saved_files[key] = raw
                    from hashlib import sha256
                    return {'asset_id': 'a-conv', 'filename': name, 'storage_key': key,
                            'sha256': sha256(raw).hexdigest(), 'media_type': DOCX_MEDIA}

                def read(self, key):
                    return saved_files[key]

            store = _Store()
            orig_ref = {'asset_id': 'a-orig', 'filename': '原卷.doc', 'storage_key': 't1/a-orig.doc',
                        'sha256': '1' * 64, 'media_type': 'application/msword', 'source_purpose': 'template'}
            conv = convert_uploaded_template_doc(store, 't1', orig_ref, b'old-binary-doc')
            self.assertEqual(conv['media_type'], DOCX_MEDIA)
            self.assertEqual(conv['original_input_ref']['asset_id'], 'a-orig')

            from hashlib import sha256
            saved_files['t1/old.doc'] = b'old-binary-doc'
            bundle = {'assets': [{'role': 'original', 'asset_id': 'a-old', 'filename': 'old.doc',
                                  'storage_key': 't1/old.doc', 'sha256': sha256(b'old-binary-doc').hexdigest(),
                                  'media_type': 'application/msword', 'source_purpose': 'template'}]}
            data, refs = read_legacy_reference_docx(bundle, 't1', 'rev1', store)
            self.assertEqual(data, fake_docx)
            self.assertEqual(refs['original_media_type'], 'application/msword')

    def test_partial_inplace_replaces_first_two_sections_and_keeps_rest_and_image(self):
        source = _chinese_multi_section_docx(with_tail_image=True)
        nodes = [
            _node('sec1', 'section', None, 0, '一、识字写字'),
            _node('q1', 'question', 'sec1', 0, '新出的第一题：根据拼音写词语。', None),
            _node('sec2', 'section', None, 1, '二、基础知识运用'),
            _node('q2', 'question', 'sec2', 0, '新出的第二题：按要求完成练习。', None),
            _node('q2_1', 'subquestion', 'q2', 0, '选出正确读音。', '（1）'),
        ]
        content = {'schema_version': 1, 'mode': 'draft_first_v1', 'revision': 1,
                   'title': '四年级上册语文第一、二单元练习卷', 'status': 'EDITABLE_DRAFT',
                   'completeness_issues': [], 'nodes': nodes}
        result = preview_inplace_word(source, content, _spec())
        doc = Document(BytesIO(result['docx']))
        full_text = '\n'.join(p.text for p in doc.paragraphs)
        lines = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        self.assertIn('四年级上册语文第一、二单元练习卷', full_text)
        self.assertNotIn('四年级语文', lines)
        self.assertNotIn('阶段性练习', lines)
        self.assertIn('时量：100分钟', full_text)
        self.assertNotIn('时量：90分钟', full_text)
        self.assertIn('第1部分 积累与运用(70分)', full_text)
        self.assertIn('一、识字写字', full_text)
        self.assertIn('新出的第一题：根据拼音写词语。', full_text)
        self.assertIn('二、基础知识运用', full_text)
        self.assertIn('新出的第二题：按要求完成练习。', full_text)
        self.assertNotIn('旧看拼音写词语内容', full_text)
        self.assertNotIn('旧基础运用内容', full_text)
        self.assertIn('三、保留旧题三(15分)', full_text)
        self.assertIn('原卷第三大题正文保持不变', full_text)
        self.assertIn('第2部分 表达与交流(30分)', full_text)
        self.assertIn('四、看图写话(30分)', full_text)
        self.assertIn('原卷第四大题看图写话要求保持不变', full_text)
        with ZipFile(BytesIO(result['docx'])) as pkg:
            root = ET.fromstring(pkg.read('word/document.xml'))
        assert_ooxml_tree_integrity(root, content)
        blips = root.findall('.//{http://schemas.openxmlformats.org/drawingml/2006/main}blip')
        self.assertEqual(len(blips), 1)
