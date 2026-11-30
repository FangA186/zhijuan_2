"""Trusted public diagram identity and student-only materialization contracts."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from services.diagram_assets import (diagram_asset_matches, load_native_diagram_png,
    materialize_public_candidate, save_diagram)
from services.diagram_public_render import render_public_diagram


SPECS = [
    {'kind': 'pinyin', 'syllables': ['chūn', 'tiān'], 'blank_count': 2},
    {'kind': 'mind_map', 'nodes': [{'id': 'a', 'text': '观察', 'blank': False},
        {'id': 'b', 'text': '', 'blank': True}], 'edges': [{'from': 'a', 'to': 'b'}]},
    {'kind': 'dialogue', 'left': '一起整理图书吧。', 'right': '我来分类。'}]


class PublicDiagramTests(unittest.TestCase):
    def test_deterministic_public_png_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory, patch(
                'services.diagram_assets.ASSET_DIR', Path(directory)):
            for spec in SPECS:
                ref = save_diagram(spec)
                self.assertTrue(diagram_asset_matches(ref['asset_id'], ref['alt']))
                png = load_native_diagram_png(ref['asset_id'], ref['alt'])
                self.assertTrue(png.startswith(b'\x89PNG'))
                self.assertEqual(png, render_public_diagram(spec)[0])
                self.assertFalse(diagram_asset_matches(ref['asset_id'], ref['alt'] + '改变'))
                (Path(directory) / (ref['asset_id'] + '.png')).write_bytes(b'corrupt')
                self.assertFalse(diagram_asset_matches(ref['asset_id'], ref['alt']))

    def test_answer_or_invalid_graph_rejected(self):
        invalid = [
            {'kind': 'pinyin', 'syllables': ['春'], 'blank_count': 1},
            {'kind': 'pinyin', 'syllables': ['chūn'], 'blank_count': 2},
            {'kind': 'pinyin', 'syllables': ['chūn'], 'blank_count': 1, 'answer': '春'},
            {'kind': 'mind_map', 'nodes': [{'id': 'a', 'text': '答案', 'blank': True}], 'edges': []},
            {'kind': 'mind_map', 'nodes': [{'id': 'a', 'text': '节点', 'blank': False}],
             'edges': [{'from': 'a', 'to': 'missing'}]},
            {'kind': 'unknown'}, {'kind': 'dialogue', 'left': 'x' * 33, 'right': 'y'}]
        for spec in invalid:
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                render_public_diagram(spec)

    def test_public_materializer_does_not_need_private(self):
        with tempfile.TemporaryDirectory() as directory, patch(
                'services.diagram_assets.ASSET_DIR', Path(directory)):
            candidate = {'public': {'prompt': [{'type': 'diagram', 'spec': SPECS[0]}],
                'options': [], 'children': []}}
            output = materialize_public_candidate(candidate)
            self.assertEqual(set(output), {'public'})
            self.assertEqual(output['public']['prompt'][0]['type'], 'asset')
            self.assertEqual(candidate['public']['prompt'][0]['type'], 'diagram')
            candidate['public']['prompt'] = [output['public']['prompt'][0]]
            with self.assertRaises(ValueError):
                materialize_public_candidate(candidate)

    def test_legacy_counting_rods_still_verified(self):
        with tempfile.TemporaryDirectory() as directory, patch(
                'services.diagram_assets.ASSET_DIR', Path(directory)):
            ref = save_diagram({'kind': 'counting_rods', 'values': [1, 3]})
            self.assertTrue(diagram_asset_matches(ref['asset_id'], ref['alt']))

    def test_ten_node_public_graph_has_bounded_alt_and_horizontal_layout(self):
        from PIL import Image
        from io import BytesIO
        spec = {'kind': 'mind_map', 'nodes': [
            {'id': f'n{i}', 'text': '公开观察' if i < 5 else '', 'blank': i >= 5}
            for i in range(10)], 'edges': [{'from': f'n{i}', 'to': f'n{i+5}'} for i in range(5)]}
        png, alt = render_public_diagram(spec)
        self.assertLessEqual(len(alt), 500)
        self.assertEqual(Image.open(BytesIO(png)).size, (1100, 220))
        for syllable in (None, 123):
            with self.assertRaises(ValueError):
                render_public_diagram({'kind': 'pinyin', 'syllables': [syllable], 'blank_count': 1})

    def test_author_schema_and_materialized_public_schema_agree(self):
        import json
        import jsonschema
        root = Path(__file__).resolve().parents[1]
        author = json.loads((root / 'contracts/candidate.schema.json').read_text())
        diagram = next(item for item in author['$defs']['Block']['oneOf']
            if item.get('properties', {}).get('type', {}).get('const') == 'diagram')
        public = json.loads((root / 'contracts/public-question.schema.json').read_text())
        for spec in SPECS:
            jsonschema.validate({'type': 'diagram', 'spec': spec}, diagram)
            jsonschema.validate(spec, public['$defs']['PublicDiagramSpec'])
