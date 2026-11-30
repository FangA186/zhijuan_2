"""Mechanical-equivalence gate rejects each protected boundary independently."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch
import time

from services.reference_layout.native_source_normalization_prepare import (
    _require_equivalent, _logical_frames, prepare_equivalent_native_source, NativeNormalizationError, FO)


class NormalizationGateTests(TestCase):
    def report(self):
        return {'all_registered_images_located': True, 'registered_frame_count_matches': True,
            'pages': [{'source_chars': 12, 'normalized_chars': 12, 'outside_changed_pixels': 0,
                'normalized_frames': [{'missing_ink_beyond_one_pixel': 0, 'extra_ink_beyond_one_pixel': 0}]}]}

    def test_exact_checks_admit_only_mechanical_pass(self):
        report = self.report(); _require_equivalent(report)
        self.assertEqual(report['status'], 'PASS'); self.assertTrue(report['accepted'])

    def test_each_bad_boundary_rejects_instead_of_lowering_tolerance(self):
        changes = [lambda r: r.update(all_registered_images_located=False),
            lambda r: r.update(registered_frame_count_matches=False),
            lambda r: r['pages'][0].update(normalized_chars=11),
            lambda r: r['pages'][0].update(outside_changed_pixels=1),
            lambda r: r['pages'][0]['normalized_frames'][0].update(missing_ink_beyond_one_pixel=1),
            lambda r: r['pages'][0]['normalized_frames'][0].update(extra_ink_beyond_one_pixel=1)]
        for change in changes:
            report = self.report(); change(report)
            with self.assertRaises(NativeNormalizationError): _require_equivalent(report)
            self.assertEqual(report['status'], 'FAIL'); self.assertFalse(report['accepted'])

    def frames(self):
        return {'frames': [{'kind': 'image', 'payload_sha256': 'original', 'width': '1cm', 'height': '2cm',
            'graphic_properties': {'{%s}margin-%s' % (FO, side): '0cm' for side in ('left','right','top','bottom')}}]}

    def test_source_and_actual_sha_frame_must_be_unique_and_exact_zero_margin(self):
        source = self.frames(); actual = deepcopy(source); actual['frames'][0]['payload_sha256'] = 'new'
        manifest = {'objects': [{'relationship_id': 'r', 'original_media_sha256': 'original', 'normalized_media_sha256': 'new'}]}
        self.assertEqual(len(_logical_frames(source, actual, manifest)), 1)
        for change in [lambda f: f['frames'].append(deepcopy(f['frames'][0])),
                lambda f: f['frames'][0].update(width='1.001cm'),
                lambda f: f['frames'][0]['graphic_properties'].update({'{%s}margin-left' % FO: '0.319cm'})]:
            bad = deepcopy(actual); change(bad)
            with self.assertRaises(ValueError): _logical_frames(source, bad, manifest)

    def test_expired_prepare_rejects_before_converter(self):
        with patch('services.reference_layout.native_source_normalization_prepare.docx_to_pdf') as converter:
            with self.assertRaises(TimeoutError): prepare_equivalent_native_source(b'not-read', time.monotonic()-1)
        converter.assert_not_called()
