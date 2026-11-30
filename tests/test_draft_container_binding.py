"""Container mappings are explicit, complete, version-bound and number-independent."""
from copy import deepcopy
from io import BytesIO
from unittest import TestCase
from docx import Document
from docx.enum.section import WD_SECTION
from services.draft_first.container_binding import compile_container_binding
from services.draft_first.template_inventory import template_inventory


def sample(multiple=False):
    document = Document()
    document.add_paragraph('原学校旧标题')
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = '得分'
    table.cell(0, 1).text = '原第一大题'
    document.add_paragraph('原题，不能保留')
    if multiple:
        document.add_section(WD_SECTION.NEW_PAGE)
        document.add_paragraph('第二节旧题')
    raw = BytesIO()
    document.save(raw)
    content = {'revision': 6, 'nodes': [
        {'node_id': 'different-alpha', 'kind': 'section', 'parent_id': None, 'order': 0},
        {'node_id': 'different-beta', 'kind': 'section', 'parent_id': None, 'order': 1}]}
    inventory = template_inventory(raw.getvalue())
    entries = []
    for i, block in enumerate(inventory['blocks']):
        role = ['header', 'section_frame', 'body_style'][i] if i < 3 else 'replaced_content'
        fields = []
        if role in {'header', 'section_frame'}:
            for j, p in enumerate(block['paragraphs']):
                field = 'title' if role == 'header' else 'score_label' if j == 0 else 'section_title'
                fields.append({'paragraph_id': p['paragraph_id'], 'field': field})
        entries.append({'block_id': block['block_id'], 'role': role, 'fields': fields})
    proposal = {'schema_version': 1, 'source_sha256': inventory['source_sha256'], 'source_blocks': entries,
        'sections': [{'node_id': n['node_id'], 'frame_block_id': 'b1', 'body_style_block_id': 'b2',
                      'section_index': i if multiple else 0} for i, n in enumerate(content['nodes'])]}
    return raw.getvalue(), content, proposal


class ContainerBinding(TestCase):
    def test_one_source_frame_can_cover_different_new_section_count(self):
        raw, content, proposal = sample()
        result = compile_container_binding(raw, content, proposal)
        self.assertEqual(result['content_revision'], 6)
        self.assertEqual(len(result['proposal']['sections']), 2)
        self.assertNotIn('原学校', str(result))

    def test_every_source_block_needs_classification(self):
        raw, content, proposal = sample()
        proposal['source_blocks'].pop()
        with self.assertRaisesRegex(ValueError, '逐项分类'):
            compile_container_binding(raw, content, proposal)

    def test_unclassified_fixed_text_is_rejected(self):
        raw, content, proposal = sample()
        proposal['source_blocks'][1]['fields'].pop()
        with self.assertRaisesRegex(ValueError, '完整分类'):
            compile_container_binding(raw, content, proposal)

    def test_current_sections_cannot_be_omitted_or_reordered(self):
        raw, content, proposal = sample()
        proposal['sections'].reverse()
        with self.assertRaisesRegex(ValueError, '内容顺序'):
            compile_container_binding(raw, content, proposal)

    def test_source_hash_prevents_template_substitution(self):
        raw, content, proposal = sample()
        proposal['source_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, '来源已改变'):
            compile_container_binding(raw, content, proposal)

    def test_true_multisection_requires_all_source_sections(self):
        raw, content, proposal = sample(True)
        compile_container_binding(raw, content, proposal)
        proposal['sections'][1]['section_index'] = 0
        with self.assertRaisesRegex(ValueError, '多分节'):
            compile_container_binding(raw, content, proposal)

    def test_content_change_changes_binding_fingerprint(self):
        raw, content, proposal = sample()
        before = compile_container_binding(raw, content, proposal)
        updated = deepcopy(content)
        updated['nodes'][0]['text'] = '新的章节标题'
        after = compile_container_binding(raw, updated, proposal)
        self.assertNotEqual(before['binding_hash'], after['binding_hash'])
