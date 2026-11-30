"""Profile numbering prefixes retain raw source whitespace through rendering."""
from io import BytesIO
import unittest

from docx import Document

from services.reference_layout.native_manifest import compile_native_manifest
from services.reference_layout.native_render import render_native_public
from services.reference_layout.native_semantics import compile_profile
from tests.test_native_public_renderer import question
from tests.test_native_semantics_v2 import fixture


class NativeNumberingSourceWhitespaceTests(unittest.TestCase):
    def test_compiled_raw_numbering_prefix_renders_without_stale_source_error(self):
        raw, structure, manifest, roles = fixture()
        doc = Document(BytesIO(raw))
        doc.paragraphs[-2].text = '\u3000 11． 旧主标题'
        doc.paragraphs[-1].text = '  （1）\u3000旧子题'
        buf = BytesIO(); doc.save(buf)
        raw = buf.getvalue()
        bindings = [{k: v for k, v in e.items() if k != 'node_hash'} for e in manifest['entries']]
        manifest = compile_native_manifest(raw, structure, bindings)
        profile = compile_profile(raw, structure, manifest, roles)
        public = []
        for owner, texts in [('mg1', ['阅读材料。', '新公开材料。', '项目', '★★']),
                ('q11', ['新主标题']), ('q11_1', ['新子题'])]:
            node = question(); node['local_id'] = owner
            node['prompt'] = [{'type': 'text', 'text': text} for text in texts]
            public.append(node)
        rendered = render_native_public(raw, structure, manifest, public,
                                       numbering_roles=profile['numbering_roles'])
        paragraphs = Document(BytesIO(rendered)).paragraphs
        self.assertEqual([p.text for p in paragraphs[-2:]],
                         ['\u3000 11． 新主标题', '  （1）\u3000新子题'])
        self.assertEqual(profile['components']['q11/prompt/0']['max_characters'], len('11． 旧主标题'))


if __name__ == '__main__':
    unittest.main()
